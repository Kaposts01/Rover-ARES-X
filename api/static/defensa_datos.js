// Defensa guiada: las cifras en vivo de la comparación de políticas y de las limitaciones (funciones puras, se prueban con node).
// El número de semillas y el nombre del escenario salen SIEMPRE de la respuesta de GET /comparacion, no se escriben a mano.
import { coma } from "./formato.js?v=r24";
import { nombreVariante, plural, tituloEscenario, textoSemillas } from "./textos.js?v=r24";

export const VARIANTES_DEFENSA = ["hibrido", "sin_rna", "sin_difuso", "sin_ag_vecino"];
export const ESCENARIO_DEFENSA_RESPALDO = "jugable_dificil";   // el primero del selector del laboratorio (la partida actual)

const texto = (n, uno, varios) => plural(n, uno, varios);
// éxitos y n de una variante, con los mismos números que la tabla del laboratorio (variantes[k].exitos / n)
function exitosDe(datos, k) {
  const v = datos && datos.variantes && datos.variantes[k];
  if (v && Number.isFinite(Number(v.exitos)) && Number.isFinite(Number(v.n))) return { exitos: Number(v.exitos), n: Number(v.n), choques: v.colisiones && Number.isFinite(Number(v.colisiones.media)) ? Number(v.colisiones.media) : null };
  const filas = (datos && Array.isArray(datos.filas) ? datos.filas : []).filter((f) => f && f.variante === k);
  if (!filas.length) return null;
  return { exitos: filas.filter((f) => f.estado === "EXITO" || f.exito === true).length, n: filas.length, choques: null };
}

export function lineasComparacionVivo(datos, rotuloEscenario = "") {
  if (!datos || typeof datos !== "object" || !datos.variantes) return ["No se pudo leer la comparación de políticas (el servidor no respondió)."];
  const lineas = [`${tituloEscenario(datos, rotuloEscenario)} · ${textoSemillas(datos)}`];
  for (const k of VARIANTES_DEFENSA) {
    const r = exitosDe(datos, k);
    if (!r) continue;
    const col = r.choques === null ? "" : ` · colisiones por misión: ${coma(r.choques, 2)}`;
    lineas.push(`${nombreVariante(k)}: ${r.exitos}/${r.n} ${r.exitos === 1 ? "éxito" : "éxitos"}${col}`);
  }
  return lineas;
}

// Paso «Limitaciones y cierre»: la partida en curso y, si la comparación está cargada, si cada técnica apagada mejora o no al híbrido.
export function lineasLimitaciones(estado, comparacion, rotuloEscenario = "") {
  const lineas = [];
  if (estado && !estado.sin_partida) {
    lineas.push(`Partida en curso: ${estado.planeta} · semilla ${estado.semilla} · paso ${estado.paso ?? "—"} · ${texto(Number(estado.vetos) || 0, "veto", "vetos")} del supervisor`);
  } else {
    lineas.push("Sin partida: inicia una misión para ver las cifras de la partida en curso.");
  }
  const h = exitosDe(comparacion, "hibrido");
  if (h) {
    const piezas = [];
    for (const k of VARIANTES_DEFENSA.slice(1)) {
      const r = exitosDe(comparacion, k);
      if (!r) continue;
      const rel = r.exitos > h.exitos ? "más éxitos que el híbrido" : r.exitos < h.exitos ? "menos éxitos que el híbrido" : "los mismos éxitos que el híbrido";
      piezas.push(`${nombreVariante(k)}: ${r.exitos}/${r.n} (${rel})`);
    }
    lineas.push(`${tituloEscenario(comparacion, rotuloEscenario)} · híbrido ${h.exitos}/${h.n}${piezas.length ? ` · ${piezas.join(" · ")}` : ""}`);
  } else {
    lineas.push("La comparación de políticas no está disponible para contrastar las limitaciones.");
  }
  return lineas;
}
