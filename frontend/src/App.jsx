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

// Permisos requeridos por página (mismos que usa el Sidebar)
const PERM = {
  NUEVO_TICKET: "VER_MENU_NUEVO_TICKET",
  TICKETS: "VER_MENU_TICKETS",
  USUARIOS: "VER_MENU_USUARIOS",
  DASHBOARD: "VER_MENU_DASHBOARDS",
  REPORTES: "VER_TICKETS_TODOS",
  CONFIGURACION: "VER_MENU_CONFIGURACION",
}

function guard(permission, element) {
  return (
    <ProtectedRoute permission={permission}>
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

        <Route path="dashboard" element={guard(PERM.DASHBOARD, <Dashboard />)} />

        <Route path="tickets" element={guard(PERM.TICKETS, <Tickets />)} />
        <Route path="tickets/:id" element={guard(PERM.TICKETS, <TicketDetail />)} />

        <Route path="crear-ticket" element={guard(PERM.NUEVO_TICKET, <CreateTicket />)} />

        <Route path="configuracion" element={guard(PERM.CONFIGURACION, <Configuracion />)} />
        <Route path="configuracion/categorias" element={guard(PERM.CONFIGURACION, <Categorias />)} />
        <Route path="configuracion/empresas" element={guard(PERM.CONFIGURACION, <Empresas />)} />
        <Route path="configuracion/tipos-ticket" element={guard(PERM.CONFIGURACION, <TiposTicket />)} />
        <Route path="configuracion/departamentos" element={guard(PERM.CONFIGURACION, <Departamentos />)} />
        <Route path="configuracion/sucursales" element={guard(PERM.CONFIGURACION, <Sucursales />)} />

        <Route path="usuarios" element={guard(PERM.USUARIOS, <Usuarios />)} />

        <Route path="reportes" element={guard(PERM.REPORTES, <Reportes />)} />
        <Route path="reportes/tickets" element={guard(PERM.REPORTES, <ReporteTickets />)} />
        <Route path="reportes/usuarios" element={guard(PERM.REPORTES, <ReporteUsuarios />)} />
        <Route path="reportes/log" element={guard(PERM.REPORTES, <ReporteLog />)} />
        <Route path="reportes/logins" element={guard(PERM.REPORTES, <ReporteLogins />)} />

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