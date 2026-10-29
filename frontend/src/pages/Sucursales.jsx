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
  Modal,
  obtenerMensajeError,
  Tarjeta,
  Vacio
} from "../components/AdminUI"

const REGIONES = [
  [1,"Arica y Parinacota"],[2,"Tarapacá"],[3,"Antofagasta"],[4,"Atacama"],[5,"Coquimbo"],[6,"Valparaíso"],[7,"Metropolitana de Santiago"],[8,"Libertador General Bernardo O'Higgins"],[9,"Maule"],[10,"Ñuble"],[11,"Biobío"],[12,"La Araucanía"],[13,"Los Ríos"],[14,"Los Lagos"],[15,"Aysén del General Carlos Ibáñez del Campo"],[16,"Magallanes y de la Antártica Chilena"]
].map(([id,nombre]) => ({id,nombre}))

const PROVINCIAS = [
[1,"Arica",1],[2,"Parinacota",1],[3,"Iquique",2],[4,"El Tamarugal",2],[5,"Tocopilla",3],[6,"El Loa",3],[7,"Antofagasta",3],[8,"Chañaral",4],[9,"Copiapó",4],[10,"Huasco",4],[11,"Elqui",5],[12,"Limarí",5],[13,"Choapa",5],[14,"Petorca",6],[15,"Los Andes",6],[16,"San Felipe de Aconcagua",6],[17,"Quillota",6],[18,"Valparaíso",6],[19,"San Antonio",6],[20,"Isla de Pascua",6],[21,"Marga Marga",6],[22,"Chacabuco",7],[23,"Santiago",7],[24,"Cordillera",7],[25,"Maipo",7],[26,"Melipilla",7],[27,"Talagante",7],[28,"Cachapoal",8],[29,"Colchagua",8],[30,"Cardenal Caro",8],[31,"Curicó",9],[32,"Talca",9],[33,"Linares",9],[34,"Cauquenes",9],[35,"Diguillín",10],[36,"Itata",10],[37,"Punilla",10],[38,"Biobío",11],[39,"Concepción",11],[40,"Arauco",11],[41,"Malleco",12],[42,"Cautín",12],[43,"Valdivia",13],[44,"Ranco",13],[45,"Osorno",14],[46,"Llanquihue",14],[47,"Chiloé",14],[48,"Palena",14],[49,"Coyhaique",15],[50,"Aysén",15],[51,"General Carrera",15],[52,"Capitán Prat",15],[53,"Última Esperanza",16],[54,"Magallanes",16],[55,"Tierra del Fuego",16],[56,"Antártica Chilena",16]
].map(([id,nombre,regionId]) => ({id,nombre,regionId}))

const COMUNAS_POR_PROVINCIA = {
1:["Arica","Camarones"],2:["General Lagos","Putre"],3:["Alto Hospicio","Iquique"],4:["Camiña","Colchane","Huara","Pica","Pozo Almonte"],5:["Tocopilla","María Elena"],6:["Calama","Ollagüe","San Pedro de Atacama"],7:["Antofagasta","Mejillones","Sierra Gorda","Taltal"],8:["Chañaral","Diego de Almagro"],9:["Copiapó","Caldera","Tierra Amarilla"],10:["Vallenar","Alto del Carmen","Freirina","Huasco"],11:["La Serena","Coquimbo","Andacollo","La Higuera","Paihuano","Vicuña"],12:["Ovalle","Combarbalá","Monte Patria","Punitaqui","Río Hurtado"],13:["Illapel","Canela","Los Vilos","Salamanca"],14:["La Ligua","Cabildo","Zapallar","Papudo","Petorca"],15:["Los Andes","San Esteban","Calle Larga","Rinconada"],16:["San Felipe","Llaillay","Putaendo","Santa María","Catemu","Panquehue"],17:["Quillota","La Cruz","La Calera","Nogales","Hijuelas"],18:["Valparaíso","Viña del Mar","Concón","Quintero","Puchuncaví","Casablanca","Juan Fernández"],19:["San Antonio","Cartagena","El Tabo","El Quisco","Algarrobo","Santo Domingo"],20:["Isla de Pascua"],21:["Quilpué","Limache","Olmué","Villa Alemana"],22:["Colina","Lampa","Tiltil"],23:["Santiago","Vitacura","San Ramón","San Miguel","San Joaquín","Renca","Recoleta","Quinta Normal","Quilicura","Pudahuel","Providencia","Peñalolén","Pedro Aguirre Cerda","Ñuñoa","Maipú","Macul","Lo Prado","Lo Espejo","Lo Barnechea","Las Condes","La Reina","La Pintana","La Granja","La Florida","La Cisterna","Independencia","Huechuraba","Estación Central","El Bosque","Conchalí","Cerro Navia","Cerrillos"],24:["Puente Alto","San José de Maipo","Pirque"],25:["San Bernardo","Buin","Paine","Calera de Tango"],26:["Melipilla","Alhué","Curacaví","María Pinto","San Pedro"],27:["Isla de Maipo","El Monte","Padre Hurtado","Peñaflor","Talagante"],28:["Codegua","Coínco","Coltauco","Doñihue","Graneros","Las Cabras","Machalí","Malloa","Mostazal","Olivar","Peumo","Pichidegua","Quinta de Tilcoco","Rancagua","Rengo","Requínoa","San Vicente de Tagua Tagua"],29:["Chépica","Chimbarongo","Lolol","Nancagua","Palmilla","Peralillo","Placilla","Pumanque","San Fernando","Santa Cruz"],30:["La Estrella","Litueche","Marchigüe","Navidad","Paredones","Pichilemu"],31:["Curicó","Hualañé","Licantén","Molina","Rauco","Romeral","Sagrada Familia","Teno","Vichuquén"],32:["Talca","San Clemente","Pelarco","Pencahue","Maule","San Rafael"],33:["Curepto","Linares","San Javier","Parral","Villa Alegre","Longaví","Colbún","Retiro","Yerbas Buenas"],34:["Cauquenes","Chanco","Pelluhue"],35:["Bulnes","Chillán","Chillán Viejo","El Carmen","Pemuco","Pinto","Quillón","San Ignacio","Yungay"],36:["Cobquecura","Coelemu","Ninhue","Portezuelo","Quirihue","Ránquil","Treguaco"],37:["San Carlos","Coihueco","San Nicolás","Ñiquén","San Fabián"],38:["Alto Biobío","Antuco","Cabrero","Laja","Los Ángeles","Mulchén","Nacimiento","Negrete","Quilaco","Quilleco","San Rosendo","Santa Bárbara","Tucapel","Yumbel"],39:["Concepción","Coronel","Chiguayante","Florida","Hualpén","Hualqui","Lota","Penco","San Pedro de La Paz","Santa Juana","Talcahuano","Tomé"],40:["Arauco","Cañete","Contulmo","Curanilahue","Lebu","Los Álamos","Tirúa"],41:["Angol","Collipulli","Curacautín","Ercilla","Lonquimay","Los Sauces","Lumaco","Purén","Renaico","Traiguén","Victoria"],42:["Temuco","Carahue","Cholchol","Cunco","Curarrehue","Freire","Galvarino","Gorbea","Lautaro","Loncoche","Melipeuco","Nueva Imperial","Padre Las Casas","Perquenco","Pitrufquén","Pucón","Saavedra","Teodoro Schmidt","Toltén","Vilcún","Villarrica"],43:["Valdivia","Corral","Lanco","Los Lagos","Máfil","Mariquina","Paillaco","Panguipulli"],44:["La Unión","Futrono","Lago Ranco","Río Bueno"],45:["Osorno","Puerto Octay","Purranque","Puyehue","Río Negro","San Juan de la Costa","San Pablo"],46:["Calbuco","Cochamó","Fresia","Frutillar","Llanquihue","Los Muermos","Maullín","Puerto Montt","Puerto Varas"],47:["Ancud","Castro","Chonchi","Curaco de Vélez","Dalcahue","Puqueldón","Queilén","Quellón","Quemchi","Quinchao"],48:["Chaitén","Futaleufú","Hualaihué","Palena"],49:["Lago Verde","Coihaique"],50:["Aysén","Cisnes","Guaitecas"],51:["Río Ibáñez","Chile Chico"],52:["Cochrane","O'Higgins","Tortel"],53:["Natales","Torres del Paine"],54:["Laguna Blanca","Punta Arenas","Río Verde","San Gregorio"],55:["Porvenir","Primavera","Timaukel"],56:["Cabo de Hornos","Antártica"]
}
const COMUNAS = Object.entries(COMUNAS_POR_PROVINCIA).flatMap(([provinciaId,nombres]) => nombres.map((nombre, i) => ({
  id: null, nombre, provinciaId: Number(provinciaId), orden: i
})))
const COMUNAS_INTERCALADAS = [
  { id: 184, nombre: "Constitución", provinciaId: 32 },
  { id: 185, nombre: "Empedrado", provinciaId: 32 },
  { id: 186, nombre: "Río Claro", provinciaId: 32 }
]
COMUNAS.splice(183, 0, ...COMUNAS_INTERCALADAS)
COMUNAS.forEach((comuna, index) => { comuna.id = index + 1 })

const FORM_VACIO = {
  modo: "crear",
  sucursalId: null,
  nomSucursal: "",
  direccion: "",
  region: "",
  provincia: "",
  comuna: "",
  activo: true
}

function obtenerSucursales(data) {
  if (Array.isArray(data)) return data
  if (Array.isArray(data?.Sucursales)) return data.Sucursales
  if (Array.isArray(data?.sucursales)) return data.sucursales
  if (Array.isArray(data?.sucursal)) return data.sucursal
  return null
}

export default function Sucursales() {
  const [sucursales, setSucursales] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  const [modal, setModal] = useState(null)
  const [errorForm, setErrorForm] = useState("")
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    cargarSucursales()
  }, [])

  async function cargarSucursales() {
    try {
      setLoading(true)
      setError("")

      const response = await api.get("/sucursal")
      const lista = obtenerSucursales(response.data)

      if (!lista) {
        throw new Error(
          "La respuesta de GET /sucursal no contiene una lista de sucursales. Revisa la estructura que devuelve el backend."
        )
      }

      setSucursales(lista)
    } catch (error) {
      console.error(error)
      setError(
        obtenerMensajeError(error, "No fue posible obtener las sucursales.")
      )
    } finally {
      setLoading(false)
    }
  }

  function abrirCrear() {
    setErrorForm("")
    setModal({ ...FORM_VACIO })
  }

  function abrirEditar(sucursal) {
    setErrorForm("")
    setModal({
      modo: "editar",
      sucursalId: sucursal.sucursalId ?? sucursal.id ?? sucursal.SucursalId,
      nomSucursal: sucursal.sucursal ?? "",
      direccion: sucursal.direccion ?? "",
      comuna: String(sucursal.comuna ?? ""),
      region: String(COMUNAS.find(c => c.id === Number(sucursal.comuna))?.provinciaId
        ? PROVINCIAS.find(p => p.id === COMUNAS.find(c => c.id === Number(sucursal.comuna)).provinciaId)?.regionId ?? ""
        : ""),
      provincia: String(COMUNAS.find(c => c.id === Number(sucursal.comuna))?.provinciaId ?? ""),
      activo: Boolean(sucursal.activo)
    })
  }

  function cerrarModal() {
    if (saving) return
    setModal(null)
    setErrorForm("")
  }

  function cambiar(campo, valor) {
    setModal(prev => {
      if (campo === "region") return { ...prev, region: valor, provincia: "", comuna: "" }
      if (campo === "provincia") return { ...prev, provincia: valor, comuna: "" }
      return { ...prev, [campo]: valor }
    })
  }

  const provinciasDisponibles = modal
    ? PROVINCIAS.filter(p => String(p.regionId) === modal.region)
    : []
  const comunasDisponibles = modal
    ? COMUNAS.filter(c => String(c.provinciaId) === modal.provincia)
    : []

  async function guardarSucursal() {
    if (!modal) return

    const nomSucursal = modal.nomSucursal.trim()
    const direccion = modal.direccion.trim()
    const comuna = Number(modal.comuna)

    if (!nomSucursal) {
      setErrorForm("Ingresa el nombre de la sucursal.")
      return
    }

    if (!direccion) {
      setErrorForm("Ingresa la dirección de la sucursal.")
      return
    }

    if (!modal.region || !modal.provincia || !modal.comuna.trim() || !Number.isInteger(comuna) || comuna <= 0) {
      setErrorForm("Selecciona región, provincia y comuna.")
      return
    }

    const payload = { nomSucursal, direccion, comuna }

    try {
      setSaving(true)
      setErrorForm("")

      if (modal.modo === "crear") {
        const response = await api.post("/sucursal", payload)
        const sucursalCreada = response.data?.Sucursal ?? response.data?.sucursal ?? {}
        const idCreado =
          sucursalCreada.sucursalId ??
          sucursalCreada.id ??
          sucursalCreada.SucursalId ??
          response.data?.SucursalId ??
          response.data?.sucursalId

        if (idCreado != null) {
          setSucursales(prev => [
            ...prev,
            {
              ...sucursalCreada,
              sucursalId: idCreado,
              nomSucursal,
              direccion,
              comuna,
              activo: sucursalCreada.activo ?? true
            }
          ])
        } else {
          // Si el backend no devuelve el ID creado, se vuelve a consultar la lista.
          await cargarSucursales()
        }
      } else {
        const activo = modal.activo ? 1 : 0
        await api.put(`/sucursal/${modal.sucursalId}`, {
          ...payload,
          activo
        })

        setSucursales(prev => prev.map(sucursal => {
          const id = sucursal.sucursalId ?? sucursal.id ?? sucursal.SucursalId
          return id === modal.sucursalId
            ? { ...sucursal, ...payload, activo: activo === 1 }
            : sucursal
        }))
      }

      setModal(null)
    } catch (error) {
      console.error(error)
      setErrorForm(
        obtenerMensajeError(
          error,
          modal.modo === "crear"
            ? "No fue posible crear la sucursal."
            : "No fue posible actualizar la sucursal."
        )
      )
    } finally {
      setSaving(false)
    }
  }

  const esCrear = modal?.modo === "crear"

  return (
    <div className="adm-page">
      <EncabezadoPagina
        titulo="Sucursales"
        descripcion="Administra las sucursales disponibles en el sistema."
        accion="Nueva sucursal"
        onAccion={abrirCrear}
      />

      <Tarjeta
        titulo="Sucursales registradas"
        resumen={loading || error ? null : contar(sucursales.length, "sucursal", "sucursales")}
      >
        {loading ? (
          <Cargando texto="Cargando sucursales..." />
        ) : error && sucursales.length === 0 ? (
          <Vacio
            icono="alerta"
            titulo="No fue posible cargar las sucursales"
            texto={error}
            accion="Reintentar"
            onAccion={cargarSucursales}
          />
        ) : sucursales.length === 0 ? (
          <Vacio
            icono="edificio"
            titulo="No hay sucursales registradas"
            texto="Crea la primera sucursal para comenzar a utilizar esta sección."
            accion="Crear sucursal"
            onAccion={abrirCrear}
          />
        ) : (
          <div className="adm-table-wrap">
            <table className="adm-table">
              <thead>
                <tr>
                  <th>Sucursal</th>
                  <th>Dirección</th>
                  <th>Comuna</th>
                  <th>Estado</th>
                  <th className="adm-col-action">Acción</th>
                </tr>
              </thead>
              <tbody>
                {sucursales.map(sucursal => {
                  const id = sucursal.sucursalId ?? sucursal.id ?? sucursal.SucursalId
                  return (
                    <tr key={id} className="adm-row">
                      <td>
                        <div className="adm-name">
                          <span className="adm-mark adm-mark--icon" aria-hidden="true">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M3 21h18M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16M9 7h2m2 0h2M9 11h2m2 0h2M9 15h2m2 0h2M10 21v-3h4v3" />
                            </svg>
                          </span>
                          <span>{sucursal.sucursal || "Sin nombre"}</span>
                        </div>
                      </td>
                      <td>{sucursal.direccion || <span className="adm-muted">No registrada</span>}</td>
                      <td>{COMUNAS.find(c => c.id === Number(sucursal.comuna))?.nombre || sucursal.comuna || "—"}</td>
                      <td>
                        <Estado
                          activo={Boolean(sucursal.activo)}
                          activoTexto="Activa"
                          inactivoTexto="Inactiva"
                        />
                      </td>
                      <td className="adm-col-action">
                        <BotonEditar
                          titulo={`Editar ${sucursal.nomSucursal || "sucursal"}`}
                          onClick={() => abrirEditar(sucursal)}
                        />
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Tarjeta>

      {modal && (
        <Modal
          titulo={esCrear ? "Nueva sucursal" : "Editar sucursal"}
          descripcion={
            esCrear
              ? "Ingresa la información de la nueva sucursal."
              : "Modifica la información de la sucursal."
          }
          onCerrar={cerrarModal}
          onEnviar={guardarSucursal}
          guardando={saving}
          error={errorForm}
          textoEnviar={esCrear ? "Crear sucursal" : "Guardar cambios"}
        >
          <Campo etiqueta="Nombre de la sucursal" id="sucursal-nombre">
            <input
              id="sucursal-nombre"
              type="text"
              value={modal.nomSucursal}
              onChange={e => cambiar("nomSucursal", e.target.value)}
              placeholder="Ej: Centro Médico Santa Lucía"
              maxLength={150}
              disabled={saving}
              autoFocus
            />
          </Campo>

          <Campo etiqueta="Dirección" id="sucursal-direccion">
            <input
              id="sucursal-direccion"
              type="text"
              value={modal.direccion}
              onChange={e => cambiar("direccion", e.target.value)}
              placeholder="Ej: Alameda 420"
              maxLength={200}
              disabled={saving}
            />
          </Campo>

          <Campo etiqueta="Región" id="sucursal-region">
            <select
              id="sucursal-region"
              value={modal.region}
              onChange={e => cambiar("region", e.target.value)}
              disabled={saving}
              required
            >
              <option value="">Selecciona una región</option>
              {REGIONES.map(region => <option key={region.id} value={String(region.id)}>{region.nombre}</option>)}
            </select>
          </Campo>

          <Campo etiqueta="Provincia" id="sucursal-provincia">
            <select
              id="sucursal-provincia"
              value={modal.provincia}
              onChange={e => cambiar("provincia", e.target.value)}
              disabled={saving || !modal.region}
              required
            >
              <option value="">Selecciona una provincia</option>
              {provinciasDisponibles.map(provincia => <option key={provincia.id} value={String(provincia.id)}>{provincia.nombre}</option>)}
            </select>
          </Campo>

          <Campo etiqueta="Comuna" id="sucursal-comuna">
            <select
              id="sucursal-comuna"
              value={modal.comuna}
              onChange={e => cambiar("comuna", e.target.value)}
              disabled={saving || !modal.provincia}
              required
            >
              <option value="">Selecciona una comuna</option>
              {comunasDisponibles.map(comuna => <option key={comuna.id} value={String(comuna.id)}>{comuna.nombre}</option>)}
            </select>
          </Campo>

          {!esCrear && (
            <div className="adm-switch-list">
              <label className="adm-switch-row" htmlFor="sucursal-activa">
                <span className="adm-switch-text">
                  <strong>Sucursal activa</strong>
                  <small>Define si la sucursal estará disponible para ser utilizada.</small>
                </span>
                <span className="adm-switch">
                  <input
                    id="sucursal-activa"
                    type="checkbox"
                    checked={modal.activo}
                    onChange={e => cambiar("activo", e.target.checked)}
                    disabled={saving}
                  />
                  <span className="adm-switch-track" />
                </span>
              </label>
            </div>
          )}
        </Modal>
      )}
    </div>
  )
}
