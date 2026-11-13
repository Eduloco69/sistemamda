import { useEffect, useState } from "react"
import api from "../services/api"
import "../styles/Admin.css"
import {
  BotonEditar,
  Campo,
  Cargando,
  contar,
  EncabezadoPagina,
  Estado,
  Interruptor,
  ListaInterruptores,
  Marca,
  Modal,
  obtenerMensajeError,
  Tarjeta,
  Vacio
} from "../components/AdminUI"

export default function Departamentos() {
  const [departamentos, setDepartamentos] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorCarga, setErrorCarga] = useState("")

  const [sucursalesDisponibles, setSucursalesDisponibles] = useState([])
  const [sucursalesSeleccionadas, setSucursalesSeleccionadas] = useState([])
  const [sucursalesVinculadas, setSucursalesVinculadas] = useState([])

  const [loadingSucursales, setLoadingSucursales] = useState(false)
  const [sucursalParaAgregar, setSucursalParaAgregar] = useState("")

  const [modalOpen, setModalOpen] = useState(false)
  const [modoEdicion, setModoEdicion] = useState(false)
  const [departamentoSeleccionado, setDepartamentoSeleccionado] = useState(null)

  const [nombre, setNombre] = useState("")
  const [tipoDepartamento, setTipoDepartamento] = useState("")
  const [activo, setActivo] = useState(true)

  const [errorForm, setErrorForm] = useState("")
  const [guardando, setGuardando] = useState(false)

  useEffect(() => {
    cargarDepartamentos()
  }, [])

  async function cargarDepartamentos() {
    try {
      setLoading(true)
      setErrorCarga("")

      const response = await api.get("/departamento")

      setDepartamentos(response.data.Departamentos || [])
    } catch (error) {
      console.error("Error obteniendo departamentos:", error)

      setErrorCarga(
        obtenerMensajeError(
          error,
          "No fue posible obtener los departamentos."
        )
      )
    } finally {
      setLoading(false)
    }
  }

  async function cargarSucursalesDisponibles() {
    try {
      setLoadingSucursales(true)

      const response = await api.get("/sucursal")

      const sucursales = response.data.Sucursales || []

      // Mostrar solamente sucursales activas.
      setSucursalesDisponibles(
        sucursales.filter(sucursal => Boolean(sucursal.activo))
      )
    } catch (error) {
      console.error("Error obteniendo sucursales:", error)

      setErrorForm(
        obtenerMensajeError(
          error,
          "No fue posible obtener las sucursales disponibles."
        )
      )
    } finally {
      setLoadingSucursales(false)
    }
  }

  async function cargarSucursalesVinculadas(departamentoId) {
    try {
      setLoadingSucursales(true)

      const response = await api.get(
        `/departamento/${departamentoId}/sucursales`
      )

      const sucursales = response.data.Sucursales || []

      setSucursalesVinculadas(sucursales)

      // Seleccionar únicamente las sucursales activas disponibles.
      const disponibles = sucursalesDisponibles.length > 0
        ? sucursalesDisponibles
        : []

      setSucursalesSeleccionadas(
        sucursales
          .filter(sucursal => Boolean(sucursal.activo))
          .filter(sucursal =>
            disponibles.some(
              disponible =>
                disponible.sucursalId === sucursal.sucursalId
            )
          )
          .map(sucursal => sucursal.sucursalId)
      )

      return sucursales
    } catch (error) {
      console.error("Error obteniendo sucursales vinculadas:", error)

      throw error
    } finally {
      setLoadingSucursales(false)
    }
  }

  async function abrirCrear() {
    setSucursalParaAgregar("")
    setModoEdicion(false)
    setDepartamentoSeleccionado(null)

    setNombre("")
    setTipoDepartamento("")
    setActivo(true)

    setSucursalesSeleccionadas([])
    setSucursalesVinculadas([])

    setErrorForm("")
    setModalOpen(true)

    await cargarSucursalesDisponibles()
  }

  async function abrirEditar(departamento) {
    setSucursalParaAgregar("")
    setModoEdicion(true)
    setDepartamentoSeleccionado(departamento)

    setNombre(departamento.nombre || "")
    setTipoDepartamento(departamento.tipoDepartamento || "")
    setActivo(Boolean(departamento.activo))

    setSucursalesSeleccionadas([])
    setSucursalesVinculadas([])

    setErrorForm("")
    setModalOpen(true)

    try {
      setLoadingSucursales(true)

      // Obtener las sucursales activas y las vinculadas.
      const [disponiblesResponse, vinculadasResponse] = await Promise.all([
        api.get("/sucursal"),
        api.get(
          `/departamento/${departamento.departamentoId}/sucursales`
        )
      ])

      const disponibles = (
        disponiblesResponse.data.Sucursales || []
      ).filter(sucursal => Boolean(sucursal.activo))

      const vinculadas = vinculadasResponse.data.Sucursales || []

      setSucursalesDisponibles(disponibles)
      setSucursalesVinculadas(vinculadas)

      setSucursalesSeleccionadas(
        vinculadas
          .filter(sucursal => Boolean(sucursal.activo))
          .filter(sucursal =>
            disponibles.some(
              disponible =>
                disponible.sucursalId === sucursal.sucursalId
            )
          )
          .map(sucursal => sucursal.sucursalId)
      )
    } catch (error) {
      console.error("Error cargando asociaciones:", error)

      setErrorForm(
        obtenerMensajeError(
          error,
          "No fue posible cargar las sucursales del departamento."
        )
      )
    } finally {
      setLoadingSucursales(false)
    }
  }

  function agregarSucursal() {
    if (!sucursalParaAgregar) return

    const sucursalId = Number(sucursalParaAgregar)

    if (sucursalesSeleccionadas.includes(sucursalId)) return

    setSucursalesSeleccionadas(actual => [
      ...actual,
      sucursalId
    ])

    setSucursalParaAgregar("")
  }

  function quitarSucursal(sucursalId) {
    setSucursalesSeleccionadas(actual =>
      actual.filter(id => id !== sucursalId)
    )
  }

  function cerrarModal() {
    if (guardando) return

    setModalOpen(false)
    setDepartamentoSeleccionado(null)
    setSucursalesSeleccionadas([])
    setSucursalesVinculadas([])
    setErrorForm("")
  }

  function cambiarSucursal(sucursalId) {
    setSucursalesSeleccionadas(actual => {
      if (actual.includes(sucursalId)) {
        return actual.filter(id => id !== sucursalId)
      }

      return [...actual, sucursalId]
    })
  }

  function obtenerDepartamentoId(response) {
    const data = response?.data

    return (
      data?.departamentoId ??
      data?.Departamento?.departamentoId ??
      data?.Departamento?.DepartamentoId ??
      data?.departamento?.departamentoId ??
      data?.departamento?.DepartamentoId ??
      data?.DepartamentoId ??
      data?.id ??
      null
    )
  }

  async function sincronizarSucursales(departamentoId) {
    const idsDisponibles = sucursalesDisponibles.map(
      sucursal => sucursal.sucursalId
    )

    // Considerar solamente las asociaciones que corresponden
    // a sucursales actualmente activas.
    const idsVinculados = sucursalesVinculadas
      .filter(sucursal =>
        idsDisponibles.includes(sucursal.sucursalId)
      )
      .map(sucursal => sucursal.sucursalId)

    const nuevasAsociaciones = sucursalesSeleccionadas.filter(
      id => !idsVinculados.includes(id)
    )

    const asociacionesEliminar = idsVinculados.filter(
      id => !sucursalesSeleccionadas.includes(id)
    )

    // Crear nuevas asociaciones.
    await Promise.all(
      nuevasAsociaciones.map(sucursalId =>
        api.post(
          `/departamento/${departamentoId}/sucursales`,
          { sucursalId }
        )
      )
    )

    // Eliminar asociaciones desmarcadas.
    await Promise.all(
      asociacionesEliminar.map(sucursalId =>
        api.delete(
          `/departamento/${departamentoId}/sucursales`,
          {
            params: {
              sucursal: sucursalId
            }
          }
        )
      )
    )
  }

  async function guardarDepartamento() {
    if (!nombre.trim()) {
      setErrorForm("Debes ingresar el nombre del departamento.")
      return
    }

    if (!tipoDepartamento.trim()) {
      setErrorForm("Debes ingresar el tipo de departamento.")
      return
    }

    try {
      setGuardando(true)
      setErrorForm("")

      let departamentoId

      if (modoEdicion) {
        departamentoId = departamentoSeleccionado.departamentoId

        await api.put(
          `/departamento/${departamentoId}`,
          {
            nombre: nombre.trim(),
            tipoDepartamento: tipoDepartamento.trim(),
            activo: activo ? true : false
          }
        )
      } else {
        const response = await api.post("/departamento", {
          nombre: nombre.trim(),
          tipoDepartamento: tipoDepartamento.trim()
        })

        departamentoId = obtenerDepartamentoId(response)

        if (sucursalesSeleccionadas.length > 0 && !departamentoId) {
          throw new Error(
            "El departamento fue creado, pero el backend no devolvió su ID. No fue posible asociar las sucursales."
          )
        }
      }

      // Sincronizar las asociaciones.
      if (departamentoId) {
        await sincronizarSucursales(departamentoId)
      }

      await cargarDepartamentos()

      setModalOpen(false)
      setDepartamentoSeleccionado(null)
    } catch (error) {
      console.error("Error guardando departamento:", error)

      setErrorForm(
        obtenerMensajeError(
          error,
          "No fue posible guardar el departamento o sus sucursales."
        )
      )
    } finally {
      setGuardando(false)
    }
  }

  return (
    <div className="adm-page">

      <EncabezadoPagina
        titulo="Departamentos"
        descripcion="Administra los departamentos disponibles en el sistema."
        accion="Nuevo departamento"
        onAccion={abrirCrear}
      />

      <Tarjeta
        titulo="Departamentos registrados"
        resumen={
          loading || errorCarga
            ? null
            : contar(
                departamentos.length,
                "departamento",
                "departamentos"
              )
        }
      >

        {loading ? (

          <Cargando texto="Cargando departamentos..." />

        ) : errorCarga && departamentos.length === 0 ? (

          <Vacio
            icono="alerta"
            titulo="No fue posible cargar los departamentos"
            texto={errorCarga}
            accion="Reintentar"
            onAccion={cargarDepartamentos}
          />

        ) : departamentos.length === 0 ? (

          <Vacio
            icono="lista"
            titulo="No hay departamentos registrados"
            texto="Crea el primer departamento para comenzar a utilizar esta sección."
            accion="Crear departamento"
            onAccion={abrirCrear}
          />

        ) : (

          <div className="adm-table-wrap">
            <table className="adm-table">

              <thead>
                <tr>
                  <th>Departamento</th>
                  <th>Tipo</th>
                  <th>Estado</th>
                  <th className="adm-col-action">Acción</th>
                </tr>
              </thead>

              <tbody>
                {departamentos.map(departamento => (
                  <tr
                    key={departamento.departamentoId}
                    className="adm-row"
                  >
                    <td>
                      <div className="adm-name">
                        <Marca icono="edificio" />
                        <span>{departamento.nombre}</span>
                      </div>
                    </td>

                    <td>
                      <span className="adm-plain">
                        {departamento.tipoDepartamento || "Sin tipo"}
                      </span>
                    </td>

                    <td>
                      <Estado activo={departamento.activo} />
                    </td>

                    <td className="adm-col-action">
                      <BotonEditar
                        titulo={`Editar ${departamento.nombre}`}
                        onClick={() => abrirEditar(departamento)}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>

            </table>
          </div>

        )}

      </Tarjeta>

      {modalOpen && (
        <Modal
          titulo={
            modoEdicion
              ? "Editar departamento"
              : "Nuevo departamento"
          }
          descripcion={
            modoEdicion
              ? "Modifica la información y las sucursales asociadas."
              : "Ingresa la información del nuevo departamento."
          }
          onCerrar={cerrarModal}
          onEnviar={guardarDepartamento}
          guardando={guardando}
          error={errorForm}
          textoEnviar={
            modoEdicion
              ? "Guardar cambios"
              : "Crear departamento"
          }
        >

          <Campo
            etiqueta="Nombre del departamento"
            id="departamento-nombre"
          >
            <input
              id="departamento-nombre"
              type="text"
              value={nombre}
              onChange={e => setNombre(e.target.value)}
              placeholder="Ej: Contabilidad"
              maxLength={40}
              disabled={guardando}
              autoFocus
            />
          </Campo>

          <Campo
            etiqueta="Tipo de departamento"
            id="departamento-tipo"
          >
            <input
              id="departamento-tipo"
              type="text"
              value={tipoDepartamento}
              onChange={e => setTipoDepartamento(e.target.value)}
              placeholder="Ej: Administrativo"
              maxLength={20}
              disabled={guardando}
            />
          </Campo>

          <div className="adm-sucursales-section">

            <div className="adm-sucursales-header">
              <div>
                <strong>Sucursales asociadas</strong>
                <p>
                  Agrega las sucursales donde estará disponible este departamento.
                </p>
              </div>
            </div>

            {loadingSucursales ? (

              <Cargando texto="Cargando sucursales..." />

            ) : (

              <>
                <div className="adm-sucursal-agregar">

                  <Campo etiqueta="Seleccionar sucursal">
                    <select
                      value={sucursalParaAgregar}
                      onChange={e => setSucursalParaAgregar(e.target.value)}
                      disabled={guardando}
                    >
                      <option value="">Selecciona una sucursal...</option>

                      {sucursalesDisponibles
                        .filter(sucursal =>
                          !sucursalesSeleccionadas.includes(
                            sucursal.sucursalId
                          )
                        )
                        .map(sucursal => (
                          <option
                            key={sucursal.sucursalId}
                            value={sucursal.sucursalId}
                          >
                            {sucursal.sucursal}
                          </option>
                        ))}
                    </select>
                  </Campo>

                  <button
                    type="button"
                    className="adm-btn-agregar-sucursal"
                    onClick={agregarSucursal}
                    disabled={!sucursalParaAgregar || guardando}
                  >
                    <span>+</span>
                    Agregar
                  </button>

                </div>

                <div className="adm-sucursales-vinculadas">

                  <div className="adm-sucursales-subheader">
                    <strong>Sucursales vinculadas</strong>

                    <span className="adm-sucursales-count">
                      {sucursalesSeleccionadas.length}
                    </span>
                  </div>

                  {sucursalesSeleccionadas.length === 0 ? (

                    <div className="adm-sucursales-empty">
                      <p>No hay sucursales vinculadas a este departamento.</p>
                    </div>

                  ) : (

                    <div className="adm-sucursales-lista">

                      {sucursalesSeleccionadas.map(sucursalId => {
                        const sucursal = sucursalesDisponibles.find(
                          item => item.sucursalId === sucursalId
                        )

                        if (!sucursal) return null

                        return (
                          <div
                            key={sucursal.sucursalId}
                            className="adm-sucursal-vinculada"
                          >

                            <div className="adm-sucursal-info">
                              <strong>{sucursal.sucursal}</strong>

                              <small>
                                {sucursal.direccion || "Sin dirección"}
                              </small>
                            </div>

                            <button
                              type="button"
                              className="adm-btn-quitar-sucursal"
                              title={`Quitar ${sucursal.sucursal}`}
                              onClick={() =>
                                quitarSucursal(sucursal.sucursalId)
                              }
                              disabled={guardando}
                            >
                              <span>×</span>
                            </button>

                          </div>
                        )
                      })}

                    </div>

                  )}

                </div>
              </>
            )}

          </div>

          {modoEdicion && (
            <ListaInterruptores>
              <Interruptor
                titulo="Departamento activo"
                descripcion="Define si el departamento estará disponible para ser utilizado."
                checked={activo}
                onChange={setActivo}
                deshabilitado={guardando}
              />
            </ListaInterruptores>
          )}

        </Modal>
      )}

    </div>
  )
}