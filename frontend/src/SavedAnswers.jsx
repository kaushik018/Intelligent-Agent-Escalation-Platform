import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useState } from "react";
import { api } from "./api";

function EditDialog({ entry, onClose }) {
  const isNew = !entry.id;
  const [question, setQuestion] = useState(entry.question ?? "");
  const [answer, setAnswer] = useState(entry.answer ?? "");
  const [error, setError] = useState("");

  const run = async (method, path, body) => {
    setError("");
    try {
      await api(method, path, body);
      onClose();
    } catch (problem) {
      setError(problem.message);
    }
  };

  const save = (event) => {
    event.preventDefault();
    if (isNew) run("POST", "/knowledge", { question, answer });
    else run("PUT", `/knowledge/${entry.source}/${entry.id}`, { question, answer });
  };

  return (
    <Dialog open fullWidth onClose={onClose}>
      <form onSubmit={save}>
        <DialogTitle>{isNew ? "Add an answer" : "Edit this answer"}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error && <Alert severity="error">{error}</Alert>}
            <TextField autoFocus required label="Question" value={question} onChange={(event) => setQuestion(event.target.value)} />
            <TextField required multiline minRows={3} label="Answer" value={answer} onChange={(event) => setAnswer(event.target.value)} />
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 3 }}>
          {!isNew && (
            <Button color="error" sx={{ mr: "auto" }} onClick={() => run("DELETE", `/knowledge/${entry.source}/${entry.id}`)}>
              Delete
            </Button>
          )}
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="contained">Save</Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}

export default function SavedAnswers({ answers }) {
  const [editing, setEditing] = useState(null);

  return (
    <Stack spacing={2}>
      <Stack direction="row" sx={{ justifyContent: "space-between", alignItems: "center" }}>
        <Typography variant="h5" component="h2">What the agent knows</Typography>
        <Button variant="contained" onClick={() => setEditing({})}>Add an answer</Button>
      </Stack>

      {answers.map((entry) => (
        <Paper key={entry.id} variant="outlined" sx={{ p: 2.5 }}>
          <Stack direction="row" spacing={2} sx={{ justifyContent: "space-between", alignItems: "flex-start" }}>
            <div>
              <Typography sx={{ fontWeight: 600 }}>{entry.question}</Typography>
              <Typography>{entry.answer}</Typography>
              {entry.source === "learned" && <Chip size="small" color="success" variant="outlined" label="Learned on a call" sx={{ mt: 1 }} />}
            </div>
            <Button aria-label={`Edit: ${entry.question}`} onClick={() => setEditing(entry)}>Edit</Button>
          </Stack>
        </Paper>
      ))}
      {answers.length === 0 && <Typography color="textSecondary">Nothing saved yet. Add the questions callers ask most.</Typography>}

      {editing && <EditDialog entry={editing} onClose={() => setEditing(null)} />}
    </Stack>
  );
}
