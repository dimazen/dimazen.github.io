const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const vm = require("node:vm");

const file = require("node:path").join(__dirname, "language.js");
const { pickLanguage, shouldRedirect } = require(file);

const supported = "en cs de es fr it ja ko pl pt-BR ru uk zh-Hans".split(" ");
const origin = "https://dimazen.github.io";

for (const [saved, preferred, expected] of [
  [null, ["de-AT", "en"], "de"],
  [null, ["pt-PT"], "pt-BR"],
  [null, ["zh-TW"], "zh-Hans"],
  [null, ["sv", "fr-CA"], "fr"],
  [null, ["en-GB", "de"], "en"],
  [null, ["sv"], "en"],
  [null, [], "en"],
  ["en", ["de"], "en"],
  ["xx", ["de"], "de"],
]) {
  test(`saved ${saved}, preferred [${preferred}] gives ${expected}`, () => {
    assert.strictEqual(pickLanguage(saved, preferred, supported), expected);
  });
}

test("only the home page redirects", () => {
  for (const path of ["/", "/index.html"]) {
    assert.ok(shouldRedirect(path, "", origin));
    assert.ok(shouldRedirect(path, "https://example.com/", origin));
  }
  assert.ok(!shouldRedirect("/privacy.html", "", origin));
  assert.ok(!shouldRedirect("/ja/", "", origin));
});

test("visitors coming from this site stay on the home page", () => {
  assert.ok(!shouldRedirect("/", origin + "/de/", origin));
});

function openHome(storage) {
  const page = { replaced: [], listeners: {} };
  const window = {
    location: { pathname: "/", origin, replace: (url) => page.replaced.push(url) },
    navigator: { languages: ["de"] },
    document: {
      referrer: "",
      documentElement: { dataset: { languages: supported.join(" ") } },
      addEventListener: (name, listener) => (page.listeners[name] = listener),
    },
  };
  Object.defineProperty(window, "localStorage", { get: storage });
  vm.runInNewContext(fs.readFileSync(file, "utf8"), window);
  return page;
}

test("blocked storage neither stops the redirect nor breaks a language link", () => {
  const page = openHome(() => {
    throw new Error("blocked");
  });
  assert.deepStrictEqual(page.replaced, ["/de/"]);
  page.listeners.click({ target: { closest: () => ({ dataset: { language: "fr" } }) } });
});

test("a clicked language is saved and wins on the next visit", () => {
  const saved = new Map();
  const storage = { getItem: (key) => saved.get(key) ?? null, setItem: (key, value) => saved.set(key, value) };
  openHome(() => storage).listeners.click({ target: { closest: () => ({ dataset: { language: "en" } }) } });
  assert.strictEqual(saved.get("spacepaper.language"), "en");
  assert.deepStrictEqual(openHome(() => storage).replaced, []);
});
