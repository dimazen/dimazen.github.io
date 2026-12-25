const STORAGE_KEY = "spacepaper.language";

function pickLanguage(saved, preferred, supported) {
  if (supported.includes(saved)) return saved;
  const base = (code) => code.toLowerCase().split("-")[0];
  for (const wanted of preferred) {
    const match =
      supported.find((code) => code.toLowerCase() === wanted.toLowerCase()) ||
      supported.find((code) => base(code) === base(wanted));
    if (match) return match;
  }
  return "en";
}

// Someone arriving from another page of this site chose to come here.
function shouldRedirect(path, referrer, origin) {
  return (path === "/" || path === "/index.html") && !referrer.startsWith(origin + "/");
}

function savedLanguage() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function saveLanguage(code) {
  try {
    localStorage.setItem(STORAGE_KEY, code);
  } catch {}
}

if (typeof module !== "undefined") {
  module.exports = { pickLanguage, shouldRedirect };
} else {
  document.addEventListener("click", (event) => {
    const link = event.target.closest("[data-language]");
    if (link) saveLanguage(link.dataset.language);
  });
  if (shouldRedirect(location.pathname, document.referrer, location.origin)) {
    const supported = document.documentElement.dataset.languages.split(" ");
    const code = pickLanguage(savedLanguage(), navigator.languages, supported);
    if (code !== "en") location.replace(`/${code}/`);
  }
}
