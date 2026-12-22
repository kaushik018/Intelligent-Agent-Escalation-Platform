import Alert from "@mui/material/Alert";
import AppBar from "@mui/material/AppBar";
import Container from "@mui/material/Container";
import Tab from "@mui/material/Tab";
import Tabs from "@mui/material/Tabs";
import Typography from "@mui/material/Typography";
import { useState } from "react";
import HelpRequests from "./HelpRequests";
import SavedAnswers from "./SavedAnswers";
import { useSalon } from "./useSalon";

export default function App() {
  const [tab, setTab] = useState("requests");
  const { requests, answers, online } = useSalon();
  const waiting = requests.filter((request) => request.status === "pending").length;

  return (
    <>
      <AppBar position="sticky">
        <Container maxWidth="md">
          <Typography variant="h6" component="h1" sx={{ pt: 2 }}>Salon AI Receptionist</Typography>
          <Tabs value={tab} onChange={(event, value) => setTab(value)} textColor="inherit" indicatorColor="secondary" slotProps={{ indicator: { sx: { bgcolor: "#fff", height: 3 } } }}>
            <Tab value="requests" label={waiting ? `Help requests (${waiting})` : "Help requests"} />
            <Tab value="answers" label="Saved answers" />
          </Tabs>
        </Container>
      </AppBar>

      <Container component="main" maxWidth="md" sx={{ py: 4 }}>
        {!online && <Alert severity="warning" sx={{ mb: 3 }}>Lost the connection to the server. Trying again...</Alert>}
        {tab === "requests" ? <HelpRequests requests={requests} /> : <SavedAnswers answers={answers} />}
      </Container>
    </>
  );
}
