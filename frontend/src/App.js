import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { CryptoDataProvider } from './context/CryptoDataContext';
import { ThemeProvider } from './components/theme-provider';
import Navbar from './components/Navbar';
import Footer from './components/Footer';
import CryptoTable from './components/CryptoTable';
import Login from './pages/Login';
import Signup from './pages/Signup';
import Dashboard from './pages/Dashboard';
import Preferences from './pages/Preferences';
import Pricing from './pages/Pricing';
import ProtectedRoute from './components/ProtectedRoute';
import AIChatOllama from './pages/AIChatOllama';
import AIChatbot from './components/AIchatbot';
import ComprehensiveTable from './components/ComprehensiveTable';
import FuturesAnalyze from './pages/Analysis/FuturesAnalyze';
import TickerAnalyze from './pages/Analysis/TickerAnalyze';
import CalendarPage from './pages/CalendarPage';
import Userguide from './pages/Userguide';
import ProfileSection from './pages/ProfileSection';
import MarketShake from './pages/MarketShake';
import LegalAccessGate from "./components/LegalAccessGate";


function AppShell() {
  const location = useLocation();
  const path = location?.pathname || '/';
  const hideAI = path.startsWith('/research') || path.startsWith('/ai-chat');

  return (
    <div className="min-h-screen bg-background font-sans antialiased">
      <LegalAccessGate />
      <Navbar />
      <main className="flex-1 py-[64px] px-4">
        <Routes>
          <Route path="/" element={<ComprehensiveTable isLandingPage={true} />} />
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/pricing" element={<Pricing />} />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/preferences"
            element={
              <ProtectedRoute>
                <Preferences />
              </ProtectedRoute>
            }
          />
          <Route 
            path="/profile" 
            element={
              <ProtectedRoute>
                <ProfileSection />
              </ProtectedRoute>
          } />
          <Route
            path="/market-shake"
            element={
              <ProtectedRoute>
                <MarketShake />
              </ProtectedRoute>
            }
          />
          <Route path="/ai-chat" element={<AIChatOllama />} />
          <Route path="/analysis/ticker" element={<TickerAnalyze />} />
          <Route path="/analysis/futures" element={<FuturesAnalyze />} />
          <Route path="*" element={<Navigate to="/" replace />} />
          <Route path="/calendar" element={
            <ProtectedRoute>
              <CalendarPage />
            </ProtectedRoute>
          }
        />
          <Route path="/userguide" element={<Userguide />} />
        </Routes>
      </main>
      {!hideAI && <AIChatbot />}
      <Footer showLandingDisclaimer={path === '/'} />
    </div>
  );
}

function App() {
  return (
    <ThemeProvider defaultTheme="dark" storageKey="crypto-ui-theme">
      <AuthProvider>
        <Router>
          <AppShell />
        </Router>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
