"use strict";
// Meteo del luogo da cui ci si collega. La posizione si chiede solo dopo un tocco,
// viene arrotondata (circa 1 km) e resta nel browser; va solo ai due servizi qui sotto.
(() => {
  const box = document.querySelector("#meteo");
  const SKY = [[0, "☀️", "Sereno"], [2, "🌤️", "Poco nuvoloso"], [3, "☁️", "Coperto"], [48, "🌫️", "Nebbia"],
    [57, "🌦️", "Pioviggine"], [67, "🌧️", "Pioggia"], [77, "🌨️", "Neve"], [82, "🌧️", "Rovesci"],
    [86, "🌨️", "Rovesci di neve"], [99, "⛈️", "Temporale"]];
  const sky = (code) => SKY.find(([max]) => code <= max) || SKY[2];

  const span = (className, textContent) => Object.assign(document.createElement("span"), { className, textContent });
  const button = (textContent, onclick) => Object.assign(document.createElement("button"), { type: "button", textContent, onclick });

  async function getJson(url) {
    const res = await fetch(url, { referrerPolicy: "no-referrer" });
    if (!res.ok) throw new Error(res.status);
    return res.json();
  }

  function remember(place) {
    try { place ? localStorage.setItem("meteo", JSON.stringify(place)) : localStorage.removeItem("meteo"); } catch { /* memoria non disponibile */ }
  }

  function ask(message) {
    const input = Object.assign(document.createElement("input"), { type: "search", placeholder: "Scrivi la tua città", required: true });
    input.setAttribute("aria-label", "Città per il meteo");
    const form = document.createElement("form");
    form.append(input, button("Cerca"));
    form.lastChild.type = "submit";
    form.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const found = (await getJson("https://geocoding-api.open-meteo.com/v1/search?count=1&language=it&name=" + encodeURIComponent(input.value))).results?.[0];
        if (!found) return ask("Città non trovata.");
        const place = { lat: found.latitude, lon: found.longitude, name: found.name };
        remember(place);
        show(place);
      } catch { ask("Meteo non disponibile, riprova."); }
    };
    box.replaceChildren(button("📍 Meteo dove sei", locate), form, ...(message ? [span("note", message)] : []));
  }

  async function show(place) {
    try {
      const w = await getJson(`https://api.open-meteo.com/v1/forecast?latitude=${place.lat}&longitude=${place.lon}` +
        "&current=temperature_2m,weather_code&daily=weather_code,temperature_2m_max,temperature_2m_min&forecast_days=4&timezone=auto");
      const [, icon, text] = sky(w.current.weather_code);
      const days = w.daily.time.slice(1).map((date, i) => {
        const [, dayIcon, dayText] = sky(w.daily.weather_code[i + 1]);
        const name = new Date(date + "T12:00").toLocaleDateString("it-IT", { weekday: "short" });
        const day = span("day", `${name} ${dayIcon} ${Math.round(w.daily.temperature_2m_min[i + 1])}/${Math.round(w.daily.temperature_2m_max[i + 1])}°`);
        day.title = dayText;
        return day;
      });
      const credit = Object.assign(document.createElement("a"), { href: "https://open-meteo.com/", target: "_blank",
        rel: "noopener noreferrer", textContent: "Open-Meteo", className: "note" });
      box.replaceChildren(span("now", `${icon} ${place.name}: ${Math.round(w.current.temperature_2m)}° ${text.toLowerCase()}`),
        ...days, button("Cambia", () => { remember(null); ask(); }), credit);
    } catch { ask("Meteo non disponibile, riprova."); }
  }

  function locate() {
    if (!navigator.geolocation) return ask("Il browser non fornisce la posizione.");
    navigator.geolocation.getCurrentPosition(async ({ coords }) => {
      const place = { lat: coords.latitude.toFixed(2), lon: coords.longitude.toFixed(2), name: "Dove sei" };
      try {
        const where = await getJson(`https://api.bigdatacloud.net/data/reverse-geocode-client?latitude=${place.lat}&longitude=${place.lon}&localityLanguage=it`);
        place.name = where.city || where.locality || place.name;
      } catch { /* resta "Dove sei" */ }
      show(place);
    }, () => ask("Posizione non concessa: scrivi la città."), { timeout: 10000, maximumAge: 600000 });
  }

  let saved = null;
  try { saved = JSON.parse(localStorage.getItem("meteo")); } catch { /* niente di salvato */ }
  if (saved) return show(saved);
  ask();
  // Se il permesso è già stato dato, il meteo compare da solo
  navigator.permissions?.query({ name: "geolocation" }).then((p) => { if (p.state === "granted") locate(); }).catch(() => {});
})();
