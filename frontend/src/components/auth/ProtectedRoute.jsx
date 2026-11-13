import { useEffect, useState } from "react"
import { Navigate, useLocation } from "react-router-dom"

import useAuth from "../../hooks/useAuth"
import Unauthorized from "../../pages/unauthorized"


export default function ProtectedRoute({ permission, children }) {

  const location = useLocation()
  const { refreshSession } = useAuth()

  const [result, setResult] = useState(null)

  useEffect(() => {

    let cancelled = false

    refreshSession().then(verifiedUser => {

      if (cancelled) return

      if (!verifiedUser) {
        setResult({ key: location.key, status: "login" })
        return
      }

      const permisos = verifiedUser.permisos || []

      const allowed =
        !permission || permisos.includes(permission)

      setResult({
        key: location.key,
        status: allowed ? "ok" : "forbidden"
      })
    })

    return () => {
      cancelled = true
    }

  }, [location.key, permission, refreshSession])


  if (!result || result.key !== location.key) {
    return <div>Cargando...</div>
  }

  if (result.status === "login") {
    return <Navigate to="/login" replace />
  }

  if (result.status === "forbidden") {

    if (location.pathname === "/tickets") {
      return <Unauthorized />
    }

    return <Navigate to="/tickets" replace />
  }

  return children
}
