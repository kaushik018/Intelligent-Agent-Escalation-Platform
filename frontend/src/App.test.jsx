import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";

const PENDING = { id: "r1", question: "Do you do bridal makeup?", caller: "Priya", status: "pending", created_at: "2026-12-01T15:00:00Z" };
let salon;
let sockets;

class FakeSocket {
  constructor() {
    sockets.push(this);
    setTimeout(() => this.onopen?.());
  }
  close() {}
}

beforeEach(() => {
  sockets = [];
  salon = { requests: [], answers: [], calls: [], answerStatus: 200 };
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.stubGlobal("fetch", vi.fn(async (path, { method, body }) => {
    salon.calls.push([method, path, body && JSON.parse(body)]);
    if (path === "/help-requests") return Response.json(salon.requests);
    if (path === "/knowledge" && method === "GET") return Response.json(salon.answers);
    if (salon.answerStatus !== 200) return Response.json({ detail: "Someone already answered this request." }, { status: salon.answerStatus });
    return Response.json({});
  }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("a new question shows up live and can be answered", async () => {
  const user = userEvent.setup();
  render(<App />);
  await screen.findByText(/Nothing right now/);

  salon.requests = [PENDING];
  await act(async () => sockets.at(-1).onmessage());
  expect(await screen.findByText("Do you do bridal makeup?")).toBeTruthy();
  expect(screen.getByRole("tab", { name: "Help requests (1)" })).toBeTruthy();

  await user.type(screen.getByLabelText(/Your answer/), "Yes, from $120.");
  await user.click(screen.getByRole("button", { name: "Send answer" }));
  expect(salon.calls).toContainEqual(["POST", "/help-requests/r1/answer", { answer: "Yes, from $120." }]);
});

test("if someone else answered first, the page says so", async () => {
  const user = userEvent.setup();
  salon.requests = [PENDING];
  salon.answerStatus = 409;
  render(<App />);
  await user.type(await screen.findByLabelText(/Your answer/), "Yes");
  await user.click(screen.getByRole("button", { name: "Send answer" }));
  expect(await screen.findByText("Someone already answered this request.")).toBeTruthy();
});

test("a saved answer can be edited", async () => {
  const user = userEvent.setup();
  salon.answers = [{ id: "k1", source: "learned", question: "Is there parking?", answer: "Yes" }];
  render(<App />);
  await user.click(screen.getByRole("tab", { name: "Saved answers" }));
  await user.click(await screen.findByRole("button", { name: "Edit: Is there parking?" }));
  await user.type(screen.getByLabelText(/^Answer/), ", behind the building");
  await user.click(screen.getByRole("button", { name: "Save" }));
  expect(salon.calls).toContainEqual(["PUT", "/knowledge/learned/k1", { question: "Is there parking?", answer: "Yes, behind the building" }]);
});

test("a lost connection is shown", async () => {
  render(<App />);
  await screen.findByText(/Nothing right now/);
  act(() => sockets.at(-1).onclose());
  expect(await screen.findByText(/Lost the connection/)).toBeTruthy();
});
