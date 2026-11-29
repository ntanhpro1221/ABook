// @vitest-environment node
import { expect, it, vi } from "vitest";
import { inspectBatches } from "./gallery_inspect.mjs";

it("publishes only after every active probe has finished, before admitting the next batch", async () => {
  const jobs = [0, 1, 2, 3, 4];
  const releases = jobs.map(() => Promise.withResolvers());
  const started = jobs.map(() => Promise.withResolvers());
  const firstFinished = Promise.withResolvers();
  const active = new Set(), seen = [], snapshots = [];
  const pending = inspectBatches(jobs, async job => {
    seen.push(job); active.add(job);
    started[job].resolve();
    await releases[job].promise;
    active.delete(job);
    if (job === 0) firstFinished.resolve();
  }, () => {
    expect(active.size).toBe(0);
    snapshots.push([...seen]);
  });
  expect(seen).toEqual([0, 1, 2, 3]);
  releases[0].resolve();
  await firstFinished.promise;
  expect(snapshots).toEqual([]);
  expect(seen).toEqual([0, 1, 2, 3]);
  for (const job of [1, 2, 3]) releases[job].resolve();
  await started[4].promise;
  expect(seen).toEqual([0, 1, 2, 3, 4]);
  expect(snapshots).toEqual([[0, 1, 2, 3]]);
  expect([...active]).toEqual([4]);
  releases[4].resolve();
  await pending;
  expect(snapshots).toEqual([[0, 1, 2, 3], [0, 1, 2, 3, 4]]);
  expect(jobs).toEqual([0, 1, 2, 3, 4]);
});

it("awaits the report publisher before starting another probe batch", async () => {
  const report = Promise.withResolvers();
  const publishing = Promise.withResolvers();
  const seen = [];
  const pending = inspectBatches([0, 1], async job => { seen.push(job); }, () => {
    publishing.resolve();
    return report.promise;
  }, 1);
  await publishing.promise;
  expect(seen).toEqual([0]);
  report.resolve();
  await pending;
  expect(seen).toEqual([0, 1]);
});

it("propagates probe failures without publishing an incomplete batch", async () => {
  const publish = vi.fn(), seen = [];
  await expect(inspectBatches([0, 1], async job => {
    seen.push(job); throw new Error("probe failed");
  }, publish, 1)).rejects.toThrow("probe failed");
  expect(publish).not.toHaveBeenCalled();
  expect(seen).toEqual([0]);
});

it("does not publish an empty matrix", async () => {
  const inspect = vi.fn(), publish = vi.fn();
  await inspectBatches([], inspect, publish);
  expect(inspect).not.toHaveBeenCalled();
  expect(publish).not.toHaveBeenCalled();
});

it.each([0, -1, 1.5, 5, NaN])("rejects an invalid batch size %s", async size => {
  await expect(inspectBatches([0], vi.fn(), vi.fn(), size)).rejects.toThrow(RangeError);
});
