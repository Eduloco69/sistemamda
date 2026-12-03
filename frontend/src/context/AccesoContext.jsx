import { createContext } from "react"

// Resultado de /auth/acceso/<pagina> para la página actual: { modo, acciones? }
export const AccesoContext = createContext({ modo: null, acciones: {} })
