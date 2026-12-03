import { useEffect, useState } from "react"

import {
  TicketPlus,
  Bot,
  ClipboardList,
  Users,
  BarChart3,
  Settings,
  FileSpreadsheet
} from "lucide-react"

import {useNavigate} from "react-router-dom"

import api from "../../services/api"

import "../../styles/Dashboard.css"


export default function Sidebar() {

  // Páginas visibles en el menú: las decide el backend (/auth/menu)
  const [paginas, setPaginas] =
    useState([])

  useEffect(() => {

    let cancelled = false

    api.get("/auth/menu")
      .then(response => {
        if (!cancelled) setPaginas(response.data?.paginas || [])
      })
      .catch(() => {
        if (!cancelled) setPaginas([])
      })

    return () => {
      cancelled = true
    }

  }, [])

  const navigate =
    useNavigate()


  const [collapsed, setCollapsed] =
    useState(false)


  const menu = [

    {
      pagina:"crear-ticket",
      label:"Nuevo Ticket",
      icon: TicketPlus,
      route:"/crear-ticket",
      primary:true
    },

    {
      pagina:"chatbot",
      label:"Asistente",
      icon: Bot,
      route:"/asistente"
    },

    {
      pagina:"tickets",
      label:"Tickets",
      icon: ClipboardList,
      route:"/tickets"
    },

    {
      pagina:"usuarios",
      label:"Usuarios",
      icon: Users,
      route:"/usuarios"
    },

    {
      pagina:"dashboard",
      label:"Dashboard",
      icon: BarChart3,
      route:"/dashboard"
    },

    {
      pagina:"reportes",
      label:"Reportes",
      icon: FileSpreadsheet,
      route:"/reportes"
    },

    {
      pagina:"configuracion",
      label:"Configuración",
      icon: Settings,
      route:"/configuracion"
    }
  ]


  return (

    <aside
      className={
        `sidebar ${
          collapsed
            ? "collapsed"
            : ""
        }`
      }
    >

      <button

        className="collapse-btn"

        onClick={() =>
          setCollapsed(
            !collapsed
          )
        }
      >
        ☰
      </button>

      <nav>
        {
          menu.map(item => {

            const Icon = item.icon

            return (

              paginas.includes(item.pagina) && (

                <button
                  key={item.pagina}
                  onClick={() => navigate(item.route)}
                  className={
                    item.primary
                      ? "menu-btn primary"
                      : "menu-btn"
                  }
                >

                  <span className="icon">
                    <Icon size={20}/>
                  </span>

                  {!collapsed && (
                    <span>{item.label}</span>
                  )}

                </button>

              )
            )
          })
        }

      </nav>

    </aside>
  )
}