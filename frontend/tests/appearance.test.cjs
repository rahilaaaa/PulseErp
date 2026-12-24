const assert = require("node:assert/strict");
const { readFileSync, readdirSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

const read = file => readFileSync(join(__dirname, "..", file), "utf8");
const css = read("src/app/styles/theme.css");
const tokens = selector => {
  const body = css.split(selector + " {")[1].split("}")[0];
  return Object.fromEntries([...body.matchAll(/--([\w-]+):\s*([^;]+);/g)].map(([, key, value]) => [key, value]));
};

test("first paint honors explicit modes and tolerates unavailable storage", () => {
  const script = read("index.html").match(/<script>([\s\S]*?)<\/script>/)[1];
  for (const [stored, expected] of [["light","light"], ["dark","dark"], [null,"dark"], ["invalid","dark"], [undefined,"dark"]]) {
    const document = { documentElement: { dataset: {} } };
    const localStorage = { getItem: key => {
      if (stored === undefined) throw new Error("Storage blocked");
      return key === "pulse.ui.theme" ? stored : null;
    }};
    vm.runInNewContext(script, { document, localStorage });
    assert.equal(document.documentElement.dataset.theme, expected);
  }
});

function luminance(hex) {
  assert.match(hex, /^#[\da-f]{6}$/i);
  const rgb = hex.slice(1).match(/../g).map(pair => parseInt(pair, 16) / 255)
    .map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
  return rgb[0] * .2126 + rgb[1] * .7152 + rgb[2] * .0722;
}

for (const mode of ["dark", "light"]) {
  test(mode + " semantic pairs meet the text and boundary contrast targets", () => {
    const values = tokens(mode === "dark" ? ":root" : ':root[data-theme="light"]');
    function contrast(ink, surface, minimum = 4.5) {
      const a = luminance(values[ink]), b = luminance(values[surface]);
      const ratio = (Math.max(a,b) + .05) / (Math.min(a,b) + .05);
      assert.ok(ratio >= minimum, ink + " on " + surface + " = " + ratio);
    }
    for (const surface of ["background", "card"]) {
      contrast("foreground", surface);
      contrast("muted-foreground", surface);
      contrast("primary", surface);
      contrast("ring", surface, 3);
    }
    contrast("input", "card", 3);
    for (const role of ["primary","accent","sidebar","sidebar-primary","notif-urgent",
      "status-new","status-progress","status-waiting","status-done","status-overdue","status-neutral"]) {
      contrast(role + "-foreground", role);
    }
    contrast("on-danger", "destructive");
    contrast("primary-foreground", "primary-hover");
  });
}

test("theme owns product colors and all CSS variables resolve", () => {
  const styles = readdirSync(join(__dirname, "../src"), { recursive: true }).filter(name => name.endsWith(".css"));
  const sources = styles.map(file => read(join("src",file)));
  const declared = new Set([...sources.join("\n").matchAll(/(--[\w-]+)\s*:/g)].map(m => m[1]));
  for (const [i, source] of sources.entries()) {
    for (const [, key] of source.matchAll(/var\((--[\w-]+)/g)) assert.ok(declared.has(key), key + " in " + styles[i]);
    if (source !== css) assert.doesNotMatch(source, /#[a-f0-9]{3,8}\b|\brgba?\(/i, styles[i]);
  }
  assert.equal(tokens(":root")["ui-row-h"], "2.5rem");
  assert.equal(tokens(':root[data-density="compact"]')["ui-row-h"], "2rem");
  assert.equal(tokens(':root[data-density="spacious"]')["ui-row-h"], "3rem");
});
