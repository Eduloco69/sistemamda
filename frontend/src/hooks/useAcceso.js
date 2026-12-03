import { useContext } from "react"
import { AccesoContext } from "../context/AccesoContext"

/*
  Modo de visualización y acciones permitidas en la página actual, decididos por el backend.
  Ej.: const { modo, puede } = useAcceso();  modo === "admin";  puede("gestionar")
*/
export default function useAcceso() {

  const acceso = useContext(AccesoContext) || {}
  const acciones = acceso.acciones || {}

  return {
    modo: acceso.modo ?? null,
    acciones,
    puede: accion => acciones[accion] === true
  }
}
