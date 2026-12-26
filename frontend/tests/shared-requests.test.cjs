const { test } = require("node:test");
const assert = require("node:assert/strict");
const { createCatalogStore } = require("../src/features/modules/catalogStore.ts");
const { sharePending } = require("../src/shared/api/pendingRequest.ts");

test("catalog shares concurrent loads and retains the result across consumers", async () => {
  let calls = 0;
  let resolve;
  const store = createCatalogStore(() => {
    calls++;
    return new Promise((done) => { resolve = done; });
  });
  const first = store.load();
  assert.equal(store.load(), first);
  assert.equal(calls, 1);
  resolve([{ key: "hrms" }]);
  await first;
  await store.load();
  assert.equal(calls, 1);
  assert.equal(store.getSnapshot().modules[0].key, "hrms");
});

test("catalog invalidation reloads once and isolated scopes keep separate data", async () => {
  let calls = 0;
  const first = createCatalogStore(async () => [{ key: String(++calls) }]);
  const second = createCatalogStore(async () => [{ key: "other-company" }]);
  await first.load();
  const reload = first.load(true);
  assert.equal(first.load(true), reload);
  await reload;
  await second.load();
  assert.equal(calls, 2);
  assert.equal(first.getSnapshot().modules[0].key, "2");
  assert.equal(second.getSnapshot().modules[0].key, "other-company");
});

test("failed catalog loads can be retried", async () => {
  let calls = 0;
  const store = createCatalogStore(async () => {
    if (++calls === 1) throw new Error("offline");
    return [];
  });
  await assert.rejects(store.load(), /offline/);
  assert.equal(store.getSnapshot().error, true);
  await store.load();
  assert.equal(store.getSnapshot().error, false);
  assert.equal(calls, 2);
});

test("pending reads share only within their scope and retry after failure", async () => {
  const requests = new Map();
  let calls = 0;
  const start = async () => { calls++; return "employee"; };
  const first = sharePending(requests, "user:company", start);
  assert.equal(sharePending(requests, "user:company", start), first);
  await sharePending(requests, "user:other-company", start);
  await first;
  assert.equal(calls, 2);
  await assert.rejects(sharePending(requests, "failure", async () => { throw new Error("offline"); }));
  assert.equal(requests.has("failure"), false);
});
