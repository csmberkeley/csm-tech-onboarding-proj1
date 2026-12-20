/**
 * Onboarding Problem 9: waitlist query hooks.
 *
 * Run with: python3 grader -q 9
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import React from "react";

import * as api from "../../utils/api";
import { PermissionError } from "../../utils/queries/helpers";
import { useDropWaitlistMutation, useWaitlistPosition } from "../../utils/queries/sections";

jest.mock("../../utils/api", () => ({
  ...jest.requireActual("../../utils/api"),
  fetchNormalized: jest.fn(),
  fetchWithMethod: jest.fn()
}));

const mockedApi = api as jest.Mocked<typeof api>;

/** Build a fake fetch Response. */
const fakeResponse = (status: number, body: unknown = {}) =>
  ({ ok: status >= 200 && status < 300, status, json: async () => body }) as Response;

/** Create a fresh query client (and wrapper) for each test so caches don't leak between tests. */
const makeWrapper = () => {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: React.ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return { queryClient, wrapper };
};

describe("Problem 9a: useWaitlistPosition", () => {
  it("fetches the position from /waitlist/<id>/position", async () => {
    mockedApi.fetchNormalized.mockResolvedValue(fakeResponse(200, { position: 3 }));
    const { wrapper } = makeWrapper();

    const { result } = renderHook(() => useWaitlistPosition(5), { wrapper });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual({ position: 3 });
    expect(mockedApi.fetchNormalized).toHaveBeenCalledWith("/waitlist/5/position");
  });

  it("caches the result under the key ['waitlist', id, 'position']", async () => {
    mockedApi.fetchNormalized.mockResolvedValue(fakeResponse(200, { position: 1 }));
    const { queryClient, wrapper } = makeWrapper();

    const { result } = renderHook(() => useWaitlistPosition(8), { wrapper });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(queryClient.getQueryData(["waitlist", 8, "position"])).toEqual({ position: 1 });
  });

  it("surfaces a PermissionError on a 4xx response", async () => {
    mockedApi.fetchNormalized.mockResolvedValue(fakeResponse(404, { detail: "nope" }));
    const { wrapper } = makeWrapper();

    const { result } = renderHook(() => useWaitlistPosition(5), { wrapper });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(PermissionError);
  });
});

describe("Problem 9b: useDropWaitlistMutation", () => {
  it("sends a PATCH to waitlist/<id>/drop", async () => {
    mockedApi.fetchWithMethod.mockResolvedValue(fakeResponse(204));
    const { wrapper } = makeWrapper();

    const { result } = renderHook(() => useDropWaitlistMutation(7), { wrapper });
    result.current.mutate();

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockedApi.fetchWithMethod).toHaveBeenCalledWith("waitlist/7/drop", api.HTTP_METHODS.PATCH);
  });

  it("invalidates the sections, waitlist, and profiles queries on success", async () => {
    mockedApi.fetchWithMethod.mockResolvedValue(fakeResponse(204));
    const { queryClient, wrapper } = makeWrapper();
    const invalidate = jest.spyOn(queryClient, "invalidateQueries");

    const { result } = renderHook(() => useDropWaitlistMutation(7), { wrapper });
    result.current.mutate();

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    const invalidatedKeys = invalidate.mock.calls.map(call => call[0]);
    expect(invalidatedKeys).toEqual(expect.arrayContaining([["sections"], ["waitlist"], ["profiles"]]));
  });

  it("errors when the server rejects the drop", async () => {
    mockedApi.fetchWithMethod.mockResolvedValue(fakeResponse(500));
    const { wrapper } = makeWrapper();

    const { result } = renderHook(() => useDropWaitlistMutation(7), { wrapper });
    result.current.mutate();

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error?.message).toBe("Failed to drop from waitlist");
  });
});
