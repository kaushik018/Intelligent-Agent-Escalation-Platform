import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useState } from "react";
import { api } from "./api";

const timeOf = (date) => (date ? new Date(date).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "");

function WaitingRequest({ request }) {
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  const send = async (event) => {
    event.preventDefault();
    setError("");
    setSending(true);
    try {
      await api("POST", `/help-requests/${request.id}/answer`, { answer });
    } catch (problem) {
      setError(problem.message);
      setSending(false);
    }
  };

  return (
    <Paper component="form" onSubmit={send} sx={{ p: 3 }}>
      <Typography variant="h6" component="h3">{request.question}</Typography>
      <Typography variant="body2" color="textSecondary" sx={{ mb: 2 }}>
        {request.caller ?? "Unknown caller"} · {timeOf(request.created_at)}
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2} sx={{ alignItems: { sm: "flex-start" } }}>
        <TextField
          fullWidth
          multiline
          required
          label="Your answer"
          helperText="The agent tells the caller right away and saves it for next time"
          value={answer}
          onChange={(event) => setAnswer(event.target.value)}
        />
        <Button type="submit" variant="contained" size="large" loading={sending} sx={{ height: 56, px: 4, flexShrink: 0 }}>
          Send answer
        </Button>
      </Stack>
    </Paper>
  );
}

export default function HelpRequests({ requests }) {
  const waiting = requests.filter((request) => request.status === "pending");
  const answered = requests.filter((request) => request.status === "resolved");

  return (
    <Stack spacing={4}>
      <Stack spacing={2}>
        <Typography variant="h5" component="h2">Waiting for you</Typography>
        {waiting.map((request) => <WaitingRequest key={request.id} request={request} />)}
        {waiting.length === 0 && (
          <Typography color="textSecondary">
            Nothing right now. Questions show up here the moment the agent needs help on a call.
          </Typography>
        )}
      </Stack>

      {answered.length > 0 && (
        <Stack spacing={2}>
          <Typography variant="h5" component="h2">Answered</Typography>
          {answered.map((request) => (
            <Paper key={request.id} variant="outlined" sx={{ p: 2.5 }}>
              <Typography sx={{ fontWeight: 600 }}>{request.question}</Typography>
              <Typography>{request.supervisor_response}</Typography>
              <Typography variant="body2" color="textSecondary">
                {request.caller ?? "Unknown caller"} · {timeOf(request.answered_at)}
              </Typography>
            </Paper>
          ))}
        </Stack>
      )}
    </Stack>
  );
}
