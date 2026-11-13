
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  Download,
  FileSpreadsheet,
  RotateCcw,
} from "lucide-react";

import api from "../services/api";
import "../styles/ReporteTickets.css";

function obtenerNombreArchivo(response, nombreBase) {
  const header = response?.headers?.["content-disposition"];

  const match = header?.match(
    /filename\*?=(?:UTF-8''|")?([^";]+)/i
  );

  if (match?.[1]) {
    try {
      return decodeURIComponent(
        match[1].replaceAll('"', "").trim()
      );
    } catch {
      return match[1].replaceAll('"', "").trim();
    }
  }

  return `${nombreBase}_${new Date()
    .toISOString()
    .slice(0, 10)}.xlsx`;
}

// Descargar archivo recibido desde la API
async function descargarArchivo(endpoint, params, nombreBase) {
  const response = await api.get(endpoint, {
    params,
    responseType: "blob",
  });

  const blob = new Blob([response.data], {
    type:
      response.headers?.["content-type"] ||
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });

  const url = window.URL.createObjectURL(blob);
  const enlace = document.createElement("a");

  enlace.href = url;
  enlace.download = obtenerNombreArchivo(response, nombreBase);

  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();

  window.URL.revokeObjectURL(url);
}

// Obtener mensaje de error de respuestas JSON o Blob
async function obtenerMensajeError(error, mensajeBase) {
  const data = error?.response?.data;

  if (data instanceof Blob) {
    try {
      const contenido = await data.text();
      const json = JSON.parse(contenido);

      return json?.Mensaje || json?.mensaje || mensajeBase;
    } catch {
      return mensajeBase;
    }
  }

  return data?.Mensaje || data?.mensaje || mensajeBase;
}

// Calcular diferencia entre fechas sin problemas de zona horaria
function diferenciaDias(fechaDesde, fechaHasta) {
  const [anioDesde, mesDesde, diaDesde] = fechaDesde
    .split("-")
    .map(Number);

  const [anioHasta, mesHasta, diaHasta] = fechaHasta
    .split("-")
    .map(Number);

  const desde = Date.UTC(anioDesde, mesDesde - 1, diaDesde);
  const hasta = Date.UTC(anioHasta, mesHasta - 1, diaHasta);

  return (hasta - desde) / (1000 * 60 * 60 * 24);
}

// Componente para encabezado de los reportes
function EncabezadoReporte({ titulo, descripcion }) {
  const navigate = useNavigate();

  return (
    <div className="reporte-tickets-header">
      <button
        type="button"
        className="reporte-volver"
        onClick={() => navigate("/reportes")}
      >
        <ArrowLeft size={18} />
        Volver a reportes
      </button>

      <div>
        <h1>{titulo}</h1>
        <p>{descripcion}</p>
      </div>
    </div>
  );
}

// ======================================================
// REPORTE DE USUARIOS
// GET /auth/exportar/usuarios
// ======================================================

export function ReporteUsuarios() {
  const [descargando, setDescargando] = useState(false);
  const [error, setError] = useState("");

  async function generarReporte() {
    setError("");
    setDescargando(true);

    try {
      await descargarArchivo(
        "/auth/exportar/usuarios",
        {},
        "reporte_usuarios"
      );
    } catch (err) {
      setError(
        await obtenerMensajeError(
          err,
          "No fue posible descargar el reporte de usuarios."
        )
      );
    } finally {
      setDescargando(false);
    }
  }

  return (
    <div className="reporte-tickets-page">
      <EncabezadoReporte
        titulo="Reporte de usuarios"
        descripcion="Descarga la información de todos los usuarios registrados en el sistema."
      />

      <div className="reporte-filtros-card">
        <div className="reporte-card-heading">
          <div className="reporte-card-icon">
            <FileSpreadsheet size={22} />
          </div>

          <div>
            <h2>Exportar usuarios</h2>
            <p>
              Listado de usuarios registrados en sistema
            </p>
          </div>
        </div>

        {error && (
          <div className="reporte-alerta" role="alert">
            {error}
          </div>
        )}

        <div className="reporte-filtros-footer">
          <button
            type="button"
            className="reporte-btn-principal"
            onClick={generarReporte}
            disabled={descargando}
          >
            <Download size={18} />
            {descargando
              ? "Generando reporte..."
              : "Descargar usuarios"}
          </button>
        </div>
      </div>
    </div>
  );
}

function ReportePorFecha({
  titulo,
  descripcion,
  endpoint,
  nombreArchivo,
}) {
  const [fechaDesde, setFechaDesde] = useState("");
  const [fechaHasta, setFechaHasta] = useState("");

  const [descargando, setDescargando] = useState(false);
  const [error, setError] = useState("");

  async function generarReporte(event) {
    event.preventDefault();
    setError("");

    if (!fechaDesde || !fechaHasta) {
      setError("Debes seleccionar ambas fechas para generar el reporte.");
      return;
    }

    if (fechaDesde > fechaHasta) {
      setError("La fecha desde no puede ser posterior a la fecha hasta.");
      return;
    }

    const dias = diferenciaDias(fechaDesde, fechaHasta);

    if (dias > 31) {
      setError("El rango de fechas no puede ser superior a 31 días.");
      return;
    }

    setDescargando(true);

    try {
      await descargarArchivo(
        endpoint,
        {
          fechaDesde,
          fechaHasta,
        },
        nombreArchivo
      );
    } catch (err) {
      setError(
        await obtenerMensajeError(
          err,
          "No fue posible descargar el reporte. Inténtalo nuevamente."
        )
      );
    } finally {
      setDescargando(false);
    }
  }

  function limpiarFiltros() {
    setFechaDesde("");
    setFechaHasta("");
    setError("");
  }

  return (
    <div className="reporte-tickets-page">
      <EncabezadoReporte
        titulo={titulo}
        descripcion={descripcion}
      />

      <form
        className="reporte-filtros-card"
        onSubmit={generarReporte}
      >
        <div className="reporte-card-heading">
          <div className="reporte-card-icon">
            <FileSpreadsheet size={22} />
          </div>

          <div>
            <h2>Periodo del reporte</h2>
            <p>
              Selecciona las fechas que deseas consultar.
              El rango máximo permitido es de 31 días.
            </p>
          </div>
        </div>

        {error && (
          <div className="reporte-alerta" role="alert">
            {error}
          </div>
        )}

        <div className="reporte-filtros-grid">
          <div className="reporte-campo">
            <label htmlFor="fechaDesde">
              Fecha desde *
            </label>

            <input
              id="fechaDesde"
              type="date"
              value={fechaDesde}
              max={fechaHasta || undefined}
              onChange={(e) => {
                setFechaDesde(e.target.value);
                setError("");
              }}
              required
            />
          </div>

          <div className="reporte-campo">
            <label htmlFor="fechaHasta">
              Fecha hasta *
            </label>

            <input
              id="fechaHasta"
              type="date"
              value={fechaHasta}
              min={fechaDesde || undefined}
              onChange={(e) => {
                setFechaHasta(e.target.value);
                setError("");
              }}
              required
            />
          </div>
        </div>

        <div className="reporte-filtros-footer">
          <button
            type="button"
            className="reporte-btn-secundario"
            onClick={limpiarFiltros}
            disabled={descargando}
          >
            <RotateCcw size={17} />
            Limpiar fechas
          </button>

          <button
            type="submit"
            className="reporte-btn-principal"
            disabled={descargando}
          >
            <Download size={18} />
            {descargando
              ? "Generando reporte..."
              : "Generar y descargar"}
          </button>
        </div>
      </form>
    </div>
  );
}

export function ReporteLog() {
  return (
    <ReportePorFecha
      titulo="Reporte de logs"
      descripcion="Descarga los registros de actividad y eventos del sistema según el periodo seleccionado."
      endpoint="/auth/exportar/logs"
      nombreArchivo="reporte_logs"
    />
  );
}

export function ReporteLogins() {
  return (
    <ReportePorFecha
      titulo="Reporte de inicios de sesión"
      descripcion="Descarga los registros de inicios de sesión de los usuarios según el periodo seleccionado."
      endpoint="/auth/exportar/logins"
      nombreArchivo="reporte_logins"
    />
  );
}
