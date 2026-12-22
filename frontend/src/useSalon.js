import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

const RECONNECT_AFTER_MS = 2000;

// Loads everything once, then reloads whenever the server says something changed.
export function useSalon() {
  const [requests, setRequests] = useState([]);
  const [answers, setAnswers] = useState([]);
  const [online, setOnline] = useState(true);

  const refresh = useCallback(async () => {
    const [newRequests, newAnswers] = await Promise.all([api("GET", "/help-requests"), api("GET", "/knowledge")]);
    setRequests(newRequests);
    setAnswers(newAnswers);
  }, []);

  useEffect(() => {
    let socket;
    let timer;
    let stopped = false;

    const connect = () => {
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${scheme}://${window.location.host}/ws`);
      const update = () => refresh().then(() => setOnline(true), () => setOnline(false));
      socket.onopen = update; // also catches up on anything missed while disconnected
      socket.onmessage = update;
      socket.onclose = () => {
        if (stopped) return;
        setOnline(false);
        timer = setTimeout(connect, RECONNECT_AFTER_MS);
      };
    };

    connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      socket.close();
    };
  }, [refresh]);

  return { requests, answers, online };
}
