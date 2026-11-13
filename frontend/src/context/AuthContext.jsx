import { createContext, useCallback, useEffect, useState } from "react"
import api from "../services/api"

export const AuthContext = createContext()

export default function AuthProvider({ children }) {

  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    verifySession()
  }, [])

  // Llama a /auth/verify. Devuelve el usuario si la respuesta es 200, si no null.
  const refreshSession = useCallback(async () => {

    try {

      const response = await api.get(
        "/auth/verify"
      )

      if (response.status !== 200) {
        setUser(null)
        return null
      }

      setUser(response.data)
      return response.data

    } catch {

      setUser(null)
      return null

    }
  }, [])

  async function verifySession() {

    try {

      await refreshSession()

    } finally {

      setLoading(false)

    }
  }

  async function login(email, password) {

    try {

      const response = await api.post(
        "/auth/login",
        {
          email,
          password
        }
      )
      await verifySession()
      return response.data

    } catch (error) {
      throw error
    }
  }

  async function logout() {

    try {

      await api.post(
        "/auth/logout"
      )

    } catch (error) {

      console.log(
        "Logout error:",
        error
      )

    }

    setUser(null)
  }

  function hasPermission(permission) {

    return (
      user?.permisos?.includes(permission)
      || false
    )
  }

  return (

    <AuthContext.Provider
      value={{
        user,
        login,
        logout,
        hasPermission,
        refreshSession,
        loading
      }}
    >

      {children}

    </AuthContext.Provider>
  )
}