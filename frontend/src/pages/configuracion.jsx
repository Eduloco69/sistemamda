
import { useNavigate } from "react-router-dom";
import {
  Ticket,
  SlidersHorizontal,
  Building2,
  Building,
  Network,
  ChevronRight,
} from "lucide-react";

import "../styles/Configuracion.css";

export default function Configuracion() {
  const navigate = useNavigate();

  const opciones = [
    {
      id: "tipos-ticket",
      titulo: "Tipo de tickets",
      descripcion:
        "Administra los tipos de tickets disponibles en el sistema.",
      icon: Ticket,
      ruta: "/configuracion/tipos-ticket",
    },
    {
      id: "categorias",
      titulo: "Categorías y subcategorías",
      descripcion:
        "Administra las categorías y subcategorías de los tickets.",
      icon: SlidersHorizontal,
      ruta: "/configuracion/categorias",
    },
    {
      id: "empresas",
      titulo: "Empresas",
      descripcion:
        "Administra las empresas asociadas al sistema.",
      icon: Building2,
      ruta: "/configuracion/empresas",
    },
    {
      id: "departamentos",
      titulo: "Departamentos",
      descripcion:
        "Administra los departamentos de las empresas.",
      icon: Network,
      ruta: "/configuracion/departamentos",
    },
    {
      id: "sucursales",
      titulo: "Sucursales",
      descripcion:
        "Administra las sucursales asociadas a las empresas.",
      icon: Building,
      ruta: "/configuracion/sucursales",
    },
  ];

  return (
    <div className="configuracion-page">
      <div className="configuracion-header">
        <h1>Configuración</h1>

        <p>
          Administra las opciones generales del sistema.
        </p>
      </div>

      <div className="configuracion-list">
        {opciones.map((opcion) => {
          const Icon = opcion.icon;

          return (
            <button
              key={opcion.id}
              type="button"
              className="configuracion-option"
              onClick={() => navigate(opcion.ruta)}
            >
              <div className="configuracion-option-icon">
                <Icon size={24} strokeWidth={2} />
              </div>

              <div className="configuracion-option-content">
                <h2>{opcion.titulo}</h2>

                <p>{opcion.descripcion}</p>
              </div>

              <div className="configuracion-option-arrow">
                <ChevronRight size={22} strokeWidth={2} />
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
