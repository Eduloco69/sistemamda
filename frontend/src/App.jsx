import {
  Routes,
  Route,
  Navigate
} from "react-router-dom"

import DashboardLayout from "./components/layout/DashboardLayout"

import Dashboard from "./pages/Dashboard"
import Tickets from "./pages/Tickets"
import TicketDetail from "./pages/TicketDetail"
import Login from "./pages/Login"
import CreateTicket from "./pages/CreateTicket"
import Chatbot from "./pages/Chatbot"
import Configuracion from "./pages/configuracion"
import Categorias from "./pages/categorias"
import Empresas from "./pages/Empresas"
import CambiarContraseña from "./pages/cambiarContraseña"
import RecuperarContraseña from "./pages/RecuperarContraseña"
import TiposTicket from "./pages/TiposTicket"
import Departamentos from "./pages/Departamentos"
import Usuarios from "./pages/Usuarios"
import Sucursales from "./pages/Sucursales"
import Reportes from "./pages/Reportes"
import ReporteTickets from "./pages/ReporteTickets"
import {
  ReporteUsuarios,
  ReporteLog,
  ReporteLogins,
} from "./pages/ReportesAdicionales";

import useAuth from "./hooks/useAuth"
import ProtectedRoute from "./components/auth/ProtectedRoute"

// Página (clave que valida el backend en /auth/acceso/<pagina>)
const PAGINA = {
  NUEVO_TICKET: "crear-ticket",
  CHATBOT: "chatbot",
  TICKETS: "tickets",
  TICKET_DETALLE: "ticket-detalle",
  USUARIOS: "usuarios",
  DASHBOARD: "dashboard",
  REPORTES: "reportes",
  CONFIGURACION: "configuracion",
}

function guard(pagina, element) {
  return (
    <ProtectedRoute pagina={pagina}>
      {element}
    </ProtectedRoute>
  )
}

export default function App() {

  const {
    user,
    loading
  } = useAuth()

  if (loading) {

    return (
      <div>
        Cargando...
      </div>
    )

  }

  if (!user) {

    return (

      <Routes>

        <Route
          path="/login"
          element={
            <Login />
          }
        />

        <Route
          path="/cambiar-contraseña"
          element={
            <CambiarContraseña />
          }
        />

        <Route
          path="/recuperar-contraseña"
          element={
            <RecuperarContraseña />
          }
        />

        <Route
          path="/"
          element={
            <Navigate
              to="/login"
              replace
            />
          }
        />

        <Route
          path="*"
          element={
            <Navigate
              to="/login"
              replace
            />
          }
        />

      </Routes>

    )
  }

  return (

    <Routes>

      <Route
        path="/"
        element={
          <DashboardLayout />
        }
      >

        <Route
          index
          element={
            <Navigate
              to="/tickets"
              replace
            />
          }
        />

        <Route path="dashboard" element={guard(PAGINA.DASHBOARD, <Dashboard />)} />

        <Route path="tickets" element={guard(PAGINA.TICKETS, <Tickets />)} />
        <Route path="tickets/:id" element={guard(PAGINA.TICKET_DETALLE, <TicketDetail />)} />

        <Route path="crear-ticket" element={guard(PAGINA.NUEVO_TICKET, <CreateTicket />)} />
        <Route path="asistente" element={guard(PAGINA.CHATBOT, <Chatbot />)} />

        <Route path="configuracion" element={guard(PAGINA.CONFIGURACION, <Configuracion />)} />
        <Route path="configuracion/categorias" element={guard(PAGINA.CONFIGURACION, <Categorias />)} />
        <Route path="configuracion/empresas" element={guard(PAGINA.CONFIGURACION, <Empresas />)} />
        <Route path="configuracion/tipos-ticket" element={guard(PAGINA.CONFIGURACION, <TiposTicket />)} />
        <Route path="configuracion/departamentos" element={guard(PAGINA.CONFIGURACION, <Departamentos />)} />
        <Route path="configuracion/sucursales" element={guard(PAGINA.CONFIGURACION, <Sucursales />)} />

        <Route path="usuarios" element={guard(PAGINA.USUARIOS, <Usuarios />)} />

        <Route path="reportes" element={guard(PAGINA.REPORTES, <Reportes />)} />
        <Route path="reportes/tickets" element={guard(PAGINA.REPORTES, <ReporteTickets />)} />
        <Route path="reportes/usuarios" element={guard(PAGINA.REPORTES, <ReporteUsuarios />)} />
        <Route path="reportes/log" element={guard(PAGINA.REPORTES, <ReporteLog />)} />
        <Route path="reportes/logins" element={guard(PAGINA.REPORTES, <ReporteLogins />)} />

      </Route>

      <Route
        path="/login"
        element={
          <Navigate
            to="/tickets"
            replace
          />
        }
      />

      <Route
        path="/cambiar-contraseña"
        element={
          <Navigate
            to="/tickets"
            replace
          />
        }
      />

      <Route
        path="/recuperar-contraseña"
        element={
          <Navigate
            to="/tickets"
            replace
          />
        }
      />

      <Route
        path="*"
        element={
          <Navigate
            to="/tickets"
            replace
          />
        }
      />

    </Routes>

  )
}