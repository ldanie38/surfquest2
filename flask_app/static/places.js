function getDirections(destination) {
  if (!navigator.geolocation) {
    window.open(`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}`, "_blank", "noopener,noreferrer");
    return;
  }

  navigator.geolocation.getCurrentPosition(
    position => {
      const origin = `${position.coords.latitude},${position.coords.longitude}`;
      const url = `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(origin)}&destination=${encodeURIComponent(destination)}`;
      window.open(url, "_blank", "noopener,noreferrer");
    },
    () => window.open(`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}`, "_blank", "noopener,noreferrer")
  );
}

function makePlaceCard(place) {
  const card = document.createElement("article");
  card.className = "place-container";

  const heading = document.createElement("h2");
  heading.textContent = place.name || "Unnamed place";
  card.append(heading);

  const address = document.createElement("p");
  address.textContent = `Address: ${place.formatted_address || "Not provided"}`;
  card.append(address);

  const rating = document.createElement("p");
  rating.textContent = `Rating: ${place.rating ?? "N/A"}/5`;
  card.append(rating);

  if (place.opening_hours && typeof place.opening_hours.open_now === "boolean") {
    const hours = document.createElement("p");
    hours.textContent = `Open now: ${place.opening_hours.open_now ? "Yes" : "No"}`;
    card.append(hours);
  }

  const mapLink = document.createElement("a");
  mapLink.href = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(place.name || place.formatted_address || "")}`;
  mapLink.target = "_blank";
  mapLink.rel = "noopener noreferrer";
  mapLink.textContent = "View on Google Maps";
  card.append(mapLink);

  if (place.formatted_address) {
    const directions = document.createElement("button");
    directions.type = "button";
    directions.textContent = "Get directions";
    directions.addEventListener("click", () => getDirections(place.formatted_address));
    card.append(directions);
  }

  return card;
}

document.addEventListener("DOMContentLoaded", () => {
  const resultsDiv = document.getElementById("results");
  const searchForm = document.getElementById("searchForm");
  const searchInput = document.getElementById("searchQuery");
  const refreshButton = document.getElementById("refreshSearchBtn");

  if (!resultsDiv || !searchForm || !searchInput) return;

  searchForm.addEventListener("submit", async event => {
    event.preventDefault();
    const query = searchInput.value.trim();
    if (!query) return;

    resultsDiv.textContent = "Searching…";
    try {
      const response = await fetch(`/search_places?query=${encodeURIComponent(query)}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Place search failed.");

      const places = Array.isArray(data.results) ? data.results : [];
      resultsDiv.replaceChildren();
      if (!places.length) {
        resultsDiv.textContent = "No places found.";
        return;
      }
      places.forEach(place => resultsDiv.append(makePlaceCard(place)));
    } catch (error) {
      resultsDiv.textContent = "Place search is temporarily unavailable. Please try again later.";
    }
  });

  if (refreshButton) {
    refreshButton.addEventListener("click", () => {
      searchInput.value = "";
      resultsDiv.replaceChildren();
      searchInput.focus();
    });
  }

  const upButton = document.getElementById("scroll-up");
  const downButton = document.getElementById("scroll-down");
  if (upButton && downButton) {
    window.addEventListener("scroll", () => {
      upButton.classList.toggle("d-none", window.scrollY < window.innerHeight / 2);
    });
    upButton.addEventListener("click", () => window.scrollBy({ top: -window.innerHeight, behavior: "smooth" }));
    downButton.addEventListener("click", () => window.scrollBy({ top: window.innerHeight, behavior: "smooth" }));
  }
});
