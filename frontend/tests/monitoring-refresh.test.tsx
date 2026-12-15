import { act, fireEvent, render, screen } from "@testing-library/react";
import { useCallback, useState } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { useRefreshLoop } from "@/hooks/use-refresh-loop";

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

function Harness({ fetchValue, paused = false }: { fetchValue: () => Promise<string>; paused?: boolean }) {
  const [value, setValue] = useState("Loading");
  const [error, setError] = useState("");
  const load = useCallback(async (current: () => boolean) => {
    try {
      const result = await fetchValue();
      if (current()) { setValue(result); setError(""); }
    } catch {
      if (current()) setError("Updates interrupted");
    }
  }, [fetchValue]);
  const refresh = useRefreshLoop(load, paused);
  return <><p>{value}</p><p>{error}</p><input aria-label="Draft name" defaultValue="My draft" /><button onClick={() => void refresh()}>Refresh</button></>;
}

it("automatically shows new data without clearing the view or unsaved input", async () => {
  vi.useFakeTimers();
  const fetchValue = vi.fn().mockResolvedValueOnce("First run").mockResolvedValue("Second run");
  render(<Harness fetchValue={fetchValue} />);
  await act(async () => {});
  fireEvent.change(screen.getByLabelText("Draft name"), { target: { value: "Unsaved edits" } });
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(screen.getByText("Second run")).toBeInTheDocument();
  expect(screen.queryByText("Loading")).not.toBeInTheDocument();
  expect(screen.getByLabelText("Draft name")).toHaveValue("Unsaved edits");
});

it("does not overlap slow requests, retains data on failure, and retries", async () => {
  vi.useFakeTimers();
  let finish!: (value: string) => void;
  const fetchValue = vi.fn().mockResolvedValueOnce("First run")
    .mockImplementationOnce(() => new Promise<string>(resolve => { finish = resolve; }))
    .mockRejectedValueOnce(new Error("offline")).mockResolvedValue("Recovered");
  render(<Harness fetchValue={fetchValue} />);
  await act(async () => {});
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  fireEvent.click(screen.getByText("Refresh"));
  window.dispatchEvent(new Event("focus"));
  await act(async () => { await vi.advanceTimersByTimeAsync(15000); });
  expect(fetchValue).toHaveBeenCalledTimes(2);
  expect(screen.getByText("First run")).toBeInTheDocument();
  await act(async () => { finish("Second run"); });
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(screen.getByText("Second run")).toBeInTheDocument();
  expect(screen.getByText("Updates interrupted")).toBeInTheDocument();
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(screen.getByText("Recovered")).toBeInTheDocument();
});

it("ignores late responses after navigation and stops after unmount", async () => {
  vi.useFakeTimers();
  let finish!: (value: string) => void;
  const oldFetch = vi.fn(() => new Promise<string>(resolve => { finish = resolve; }));
  const newFetch = vi.fn().mockResolvedValue("New monitor");
  const view = render(<Harness fetchValue={oldFetch} />);
  view.rerender(<Harness fetchValue={newFetch} />);
  await act(async () => {});
  await act(async () => { finish("Old monitor"); });
  expect(screen.getByText("New monitor")).toBeInTheDocument();
  view.unmount();
  await act(async () => { await vi.advanceTimersByTimeAsync(15000); });
  expect(newFetch).toHaveBeenCalledOnce();
});

it("pauses for editing/hidden tabs and refreshes when visible again", async () => {
  vi.useFakeTimers();
  const fetchValue = vi.fn().mockResolvedValue("A run");
  const view = render(<Harness fetchValue={fetchValue} />);
  await act(async () => {});
  view.rerender(<Harness fetchValue={fetchValue} paused />);
  await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
  expect(fetchValue).toHaveBeenCalledOnce();
  view.rerender(<Harness fetchValue={fetchValue} />);
  await act(async () => {});
  const visibility = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
  await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
  expect(fetchValue).toHaveBeenCalledTimes(2);
  visibility.mockReturnValue("visible");
  await act(async () => { document.dispatchEvent(new Event("visibilitychange")); });
  expect(fetchValue).toHaveBeenCalledTimes(3);
});
