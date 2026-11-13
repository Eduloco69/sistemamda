import { useNavigate } from "react-router-dom";
import { Ticket, ChevronRight, Users, FileClock } from "lucide-react";
import "../styles/Reportes.css";

export default function Reportes() {
  const navigate = useNavigate();

  const opciones = [
    {
      id: "tickets",
      titulo: "Reporte de tickets",
      descripcion: "Genera y descarga reportes de tickets.",
      icon: Ticket,
      ruta: "/reportes/tickets",
    },
    {
      id: "usuarios",
      titulo: "Reporte de usuarios",
      descripcion: "Genera y descarga listado de usuarios.",
      icon: Users,
      ruta: "/reportes/usuarios",
    },
    {
      id: "Auditoria",
      titulo: "Log de sistema",
      descripcion: "Extrae el log con las acciones realizadas en sistema.",
      icon: FileClock,
      ruta: "/reportes/log",
    },
    {
      id: "logins",
      titulo: "Intentos de inicio de sesión",
      descripcion: "Extrae el log con los intentos de inicio de sesión.",
      icon: FileClock,
      ruta: "/reportes/logins",
    },
  ];

  return (
    <div className="reportes-page">
      <div className="reportes-header">
        <h1>Reportes</h1>
        <p>Consulta y descarga información del sistema mediante los reportes disponibles.</p>
      </div>

      <div className="reportes-list">
        {opciones.map((opcion) => {
          const Icon = opcion.icon;
          return (
            <button key={opcion.id} type="button" className="reportes-option"
              onClick={() => navigate(opcion.ruta)}>
              <div className="reportes-option-icon"><Icon size={24} strokeWidth={2} /></div>
              <div className="reportes-option-content">
                <h2>{opcion.titulo}</h2>
                <p>{opcion.descripcion}</p>
              </div>
              <div className="reportes-option-arrow"><ChevronRight size={22} strokeWidth={2} /></div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
