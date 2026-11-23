// Cámara de la partida (ronda 24): decisiones puras, sin DOM ni THREE, que se prueban con node.

export const SEGUNDOS_SIN_TOCAR_PARA_SEGUIR = 6;   // tras mover la vista a mano, sin tocarla este tiempo, vuelve a seguir al vehículo
export const SEGUNDOS_QUIETA_SI_FUERA = 1.5;       // y si el vehículo sale de cuadro, tras esta pausa (para no pelear con el arrastre)
export const VISTAS_ORBITA = [["mapa", "Mapa"], ["todo", "Mapa completo"]];   // encuadres de la órbita que también se rotulan en el selector

// Qué debe decir el selector de cámara: el modo real; en órbita, el encuadre de «Mapa» o «Todo» si es el que está puesto.
export function valorSelectorCamara(modo, vistaOrbita) {
  if (modo && modo !== "orbita") return modo;
  return VISTAS_ORBITA.some(([v]) => v === vistaOrbita) ? vistaOrbita : "orbita";
}

// ¿Hay que volver a seguir al vehículo sin que el jugador lo pida?
// e = { siguiendo, modo, vistaOrbita, interactuando, segundosSinTocar, vehiculoFuera, seguirPermitido, cineVivo }
export function debeVolverASeguir(e) {
  if (!e || e.siguiendo || !e.seguirPermitido || e.cineVivo || e.interactuando) return false;
  if (e.modo && e.modo !== "orbita") return false;          // los demás modos ya van con el vehículo
  if (e.vistaOrbita === "todo") return false;               // «Mapa completo» es una vista fija a propósito: solo el botón la deshace
  if (e.vehiculoFuera && e.segundosSinTocar >= SEGUNDOS_QUIETA_SI_FUERA) return true;
  return e.segundosSinTocar >= SEGUNDOS_SIN_TOCAR_PARA_SEGUIR;
}

// ¿Se muestra el botón «Volver a seguir»?
export const hayQueOfrecerSeguir = ({ siguiendo, modo, cineVivo }) => !siguiendo && (!modo || modo === "orbita") && !cineVivo;
