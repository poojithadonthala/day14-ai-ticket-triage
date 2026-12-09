import { useCallback, useState } from "react";
import "./App.css";
import AuthPage from "./pages/AuthPage";
import TicketDetailPage from "./pages/TicketDetailPage";
import TicketListPage from "./pages/TicketListPage";
import { clearAuthToken, getAuthToken } from "./services/api";

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(
    () => Boolean(getAuthToken()),
  );
  const [selectedTicketId, setSelectedTicketId] = useState<number | null>(null);

  const handleBack = useCallback(() => {
    setSelectedTicketId(null);
  }, []);

  function handleLogout() {
    clearAuthToken();
    setSelectedTicketId(null);
    setIsAuthenticated(false);
  }

  if (!isAuthenticated) {
    return <AuthPage onAuthenticated={() => setIsAuthenticated(true)} />;
  }

  return (
    <>
      <div className="page" style={{ display: "flex", justifyContent: "flex-end", paddingTop: 12 }}>
        <button className="button" type="button" onClick={handleLogout}>
          Sign Out
        </button>
      </div>

      {selectedTicketId !== null ? (
        <TicketDetailPage ticketId={selectedTicketId} onBack={handleBack} />
      ) : (
        <TicketListPage onOpenTicket={setSelectedTicketId} />
      )}
    </>
  );
}

export default App;
