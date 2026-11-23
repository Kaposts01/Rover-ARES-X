// Guardián de los atajos de teclado (ronda 24): funciones puras, sin DOM propio, que se prueban con node (api/tests/test_entrada_datos.js vía test_entrada_r24.py).
// Un atajo global (WASD, flechas, dígitos del teclado numérico, H, C, F, espacio...) nunca debe actuar ni llamar a
// preventDefault mientras el jugador escribe en un campo, ni mientras el menú o un diálogo modal tienen la pantalla.

// Tipos de <input> en los que no se escribe texto: con el foco ahí los atajos de conducción siguen valiendo.
const TIPOS_SIN_TEXTO = new Set(["checkbox", "radio", "button", "submit", "reset", "image", "file", "color"]);

// ¿El elemento recibe texto (o usa las flechas) y por eso se queda con el teclado?
export function esCampoDeTexto(objetivo) {
  if (!objetivo || typeof objetivo !== "object") return false;
  if (objetivo.isContentEditable === true) return true;
  const etiqueta = String(objetivo.tagName || "").toUpperCase();
  if (etiqueta === "TEXTAREA" || etiqueta === "SELECT") return true;
  if (etiqueta === "INPUT") return !TIPOS_SIN_TEXTO.has(String(objetivo.type || "text").toLowerCase());
  const editable = typeof objetivo.getAttribute === "function" ? objetivo.getAttribute("contenteditable") : null;
  return editable !== null && editable !== undefined && String(editable).toLowerCase() !== "false";
}

// ¿Puede un atajo del juego actuar? `pantalla` = { menuVisible, modalVisible }; con Esc se deja pasar el cierre.
export function atajoDeJuegoPermitido(objetivo, pantalla = {}) {
  if (esCampoDeTexto(objetivo)) return false;
  if (pantalla.menuVisible || pantalla.modalVisible) return false;
  return true;
}
