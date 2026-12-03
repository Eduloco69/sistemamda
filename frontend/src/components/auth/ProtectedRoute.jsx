import { useEffect, useState } from "react"
import { Navigate, useLocation } from "react-router-dom"

import api from "../../services/api"
import useAuth from "../../hooks/useAuth"
import { AccesoContext } from "../../context/AccesoContext"
import Unauthorized from "../../pages/unauthorized"


/*
  En cada navegación pregunta al backend si se puede ver la página (/auth/acceso/<pagina>).
  El backend valida permisos y responde el modo de visualización ({ modo, acciones? }).
    2xx  -> muestra la página con ese modo (useAcceso)
    401  -> sesión inválida -> /login
    otro -> sin acceso      -> /tickets
*/
export default function ProtectedRoute({ pagina, children }) {

  const location = useLocation()
  const { clearSession } = useAuth()

  const [result, setResult] = useState(null)

  useEffect(() => {

    let cancelled = false

    api.get(`/auth/acceso/${pagina}`)
      .then(response => {
        if (cancelled) return
        setResult({ key: location.key, status: "ok", acceso: response.data })
      })
      .catch(error => {
        if (cancelled) return
        const status = error?.response?.status
        setResult({
          key: location.key,
          status: status === 401 ? "login" : "forbidden"
        })
      })

    return () => {
      cancelled = true
    }

  }, [location.key, pagina])


  // Sesión inválida: limpia el usuario y App muestra las rutas públicas (-> /login)
  useEffect(() => {
    if (result?.status === "login") clearSession()
  }, [result, clearSession])


  if (!result || result.key !== location.key) {
    return <div>Cargando...</div>
  }

  if (result.status === "login") {
    return <Navigate to="/login" replace />
  }

  if (result.status === "forbidden") {

    // Evita un bucle si la página sin acceso es la misma de destino
    if (location.pathname === "/tickets") {
      return <Unauthorized />
    }

    return <Navigate to="/tickets" replace />
  }

  return (
    <AccesoContext.Provider value={result.acceso}>
      {children}
    </AccesoContext.Provider>
  )
}
