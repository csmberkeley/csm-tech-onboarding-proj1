/**
 * Onboarding Problem 10: SectionCard enroll / waitlist button.
 *
 * Run with: python3 grader -q 10
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import React from "react";
import { MemoryRouter } from "react-router-dom";

import { SectionCard } from "../../components/course/SectionCard";
import * as api from "../../utils/api";

jest.mock("../../utils/api", () => ({
  ...jest.requireActual("../../utils/api"),
  fetchNormalized: jest.fn(),
  fetchWithMethod: jest.fn()
}));

// render modals inline so we don't depend on Modal's implementation
jest.mock("../../components/Modal", () => ({
  __esModule: true,
  default: function Modal(props: { children: React.ReactNode }) {
    return <div className="_mock-modal">{props.children}</div>;
  },
  ModalCloser: function ModalCloser(props: { children: React.ReactNode }) {
    return <>{props.children}</>;
  }
}));

const mockedApi = api as jest.Mocked<typeof api>;

const fakeResponse = (status: number, body: unknown = {}) =>
  ({ ok: status >= 200 && status < 300, status, json: async () => body }) as Response;

interface CardState {
  numStudentsEnrolled: number;
  capacity: number;
  numStudentsWaitlisted: number;
  waitlistCapacity: number;
  courseOpen?: boolean;
}

const renderCard = ({ courseOpen = true, ...counts }: CardState) => {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <SectionCard
          id={1}
          courseId={2}
          spacetimes={[{ id: 3, dayOfWeek: 1, startTime: "10:00:00", duration: 3600, location: "Soda 380" }]}
          mentor={{ id: 4, name: "Oski Bear", email: "oski@berkeley.edu", section: 1 }}
          description=""
          userIsCoordinator={false}
          courseOpen={courseOpen}
          {...counts}
        />
      </MemoryRouter>
    </QueryClientProvider>
  );
};

beforeEach(() => {
  // the current user has no existing profiles, so no "switch sections?" confirmation
  mockedApi.fetchNormalized.mockResolvedValue(fakeResponse(200, []));
  mockedApi.fetchWithMethod.mockResolvedValue(fakeResponse(201));
});

describe("Problem 10: SectionCard button label", () => {
  it('shows "ENROLL" when the section has open seats', () => {
    renderCard({ numStudentsEnrolled: 2, capacity: 5, numStudentsWaitlisted: 0, waitlistCapacity: 3 });
    expect(screen.getByRole("button", { name: "ENROLL" })).toBeEnabled();
  });

  it('shows "JOIN WAITLIST" when the section is full but the waitlist is not', () => {
    renderCard({ numStudentsEnrolled: 5, capacity: 5, numStudentsWaitlisted: 1, waitlistCapacity: 3 });
    expect(screen.getByRole("button", { name: "JOIN WAITLIST" })).toBeEnabled();
  });

  it('shows a disabled "FULL" when both the section and the waitlist are full', () => {
    renderCard({ numStudentsEnrolled: 5, capacity: 5, numStudentsWaitlisted: 3, waitlistCapacity: 3 });
    expect(screen.getByRole("button", { name: "FULL" })).toBeDisabled();
  });

  it('shows "ENROLL" when the waitlist is full but a seat is open', () => {
    renderCard({ numStudentsEnrolled: 4, capacity: 5, numStudentsWaitlisted: 3, waitlistCapacity: 3 });
    expect(screen.getByRole("button", { name: "ENROLL" })).toBeEnabled();
  });
});

describe("Problem 10: SectionCard enroll action", () => {
  it("enrolls directly when there is an open seat", async () => {
    renderCard({ numStudentsEnrolled: 0, capacity: 5, numStudentsWaitlisted: 0, waitlistCapacity: 3 });
    // wait for the profiles query to resolve
    await waitFor(() => expect(mockedApi.fetchNormalized).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "ENROLL" }));

    await waitFor(() => expect(mockedApi.fetchWithMethod).toHaveBeenCalled());
    expect(mockedApi.fetchWithMethod).toHaveBeenCalledWith("sections/1/students", api.HTTP_METHODS.PUT);
  });

  it("joins the waitlist when the section is full", async () => {
    renderCard({ numStudentsEnrolled: 5, capacity: 5, numStudentsWaitlisted: 0, waitlistCapacity: 3 });
    await waitFor(() => expect(mockedApi.fetchNormalized).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "JOIN WAITLIST" }));

    await waitFor(() => expect(mockedApi.fetchWithMethod).toHaveBeenCalled());
    expect(mockedApi.fetchWithMethod).toHaveBeenCalledWith("waitlist/1/add", api.HTTP_METHODS.PUT);
  });
});
