<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

// Mapa base estàndard de l'Institut Cartogràfic i Geològic de Catalunya (ICGC).
const URL_MAPA_BASE =
  "https://geoserveis.icgc.cat/servei/catalunya/mapa-base/wmts/estandard/MON3857NW/{z}/{x}/{y}.png";
const ATRIBUCIO =
  '© <a href="https://www.icgc.cat/" target="_blank" rel="noopener">Institut Cartogràfic i Geològic de Catalunya</a>';
// Zoom màxim en ajustar el mapa a les parades, perquè una sola parada no
// quedi massa a prop.
const ZOOM_MAXIM_AJUST = 16;

const props = defineProps({
  // Parades de la ruta en l'ordre en què s'han de fer.
  parades: { type: Array, required: true },
  // Text de la ubicació de cada parada, el mateix que es mostra a la llista.
  llocDe: { type: Function, required: true },
  // Noms dels tipus de parada ("Recollida", "Lliurament").
  tipus: { type: Object, required: true },
  // Nom accessible del mapa; canvia quan es mostra la ruta de demà (US25).
  etiqueta: { type: String, default: "Mapa amb les parades de la ruta d'avui" },
  // Recorregut pels carrers (US23): `{ geometria, distancia_m, durada_s }`.
  // `undefined` mentre es carrega i `null` si no se n'ha pogut obtenir cap.
  recorregut: { type: Object, default: undefined },
  // Opcional: nom de cada parada quan no n'hi ha prou amb el tipus (p. ex. les
  // devolucions de la US9, "Recollida a casa").
  nomDe: { type: Function, default: null },
});

const contenidor = ref(null);
let mapa = null;
let capaParades = null;

function coordenada(valor) {
  // L'API pot enviar els decimals com a número o com a text.
  if (valor === null || valor === undefined || valor === "") {
    return null;
  }
  const numero = Number(valor);
  return Number.isFinite(numero) ? numero : null;
}

// Parades amb ubicació coneguda, que són les úniques que es poden situar.
const paradesAmbUbicacio = computed(() =>
  props.parades
    .map((parada) => ({
      parada,
      latitud: coordenada(parada.adreca?.latitud),
      longitud: coordenada(parada.adreca?.longitud),
    }))
    .filter(({ latitud, longitud }) => latitud !== null && longitud !== null),
);

const senseUbicacio = computed(() => props.parades.length - paradesAmbUbicacio.value.length);

// Punts del recorregut en l'ordre de Leaflet, `[latitud, longitud]`. L'API
// els envia com a `[longitud, latitud]`; si la geometria no és vàlida es
// considera que no hi ha recorregut.
const puntsRecorregut = computed(() => {
  const geometria = props.recorregut?.geometria;
  if (!Array.isArray(geometria) || geometria.length < 2) {
    return null;
  }
  const punts = [];
  for (const punt of geometria) {
    const longitud = Array.isArray(punt) ? coordenada(punt[0]) : null;
    const latitud = Array.isArray(punt) ? coordenada(punt[1]) : null;
    if (latitud === null || longitud === null) {
      return null;
    }
    punts.push([latitud, longitud]);
  }
  return punts;
});

const recorregutCarregat = computed(() => props.recorregut !== undefined);

// Només s'espera un recorregut quan hi ha almenys dues parades al mapa.
const avisRecorregut = computed(() => {
  if (!recorregutCarregat.value || puntsRecorregut.value || paradesAmbUbicacio.value.length < 2) {
    return "";
  }
  return "No s'ha pogut calcular el recorregut pels carrers. Les parades surten al mapa numerades en l'ordre de la ruta.";
});

function textDistancia(metres) {
  if (metres < 1000) {
    return `${Math.round(metres)} m`;
  }
  const km = (metres / 1000).toLocaleString("ca-ES", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  return `${km} km`;
}

function textDurada(segons) {
  const minuts = Math.max(1, Math.round(segons / 60));
  if (minuts < 60) {
    return `${minuts} min`;
  }
  const hores = Math.floor(minuts / 60);
  const resta = minuts % 60;
  return resta ? `${hores} h ${resta} min` : `${hores} h`;
}

const resumRecorregut = computed(() => {
  if (!puntsRecorregut.value) {
    return null;
  }
  const distancia = coordenada(props.recorregut.distancia_m);
  const durada = coordenada(props.recorregut.durada_s);
  return {
    distancia: distancia !== null && distancia >= 0 ? textDistancia(distancia) : null,
    durada: durada !== null && durada >= 0 ? textDurada(durada) : null,
  };
});

const avis = computed(() => {
  if (props.parades.length === 0 || senseUbicacio.value === 0) {
    return "";
  }
  if (paradesAmbUbicacio.value.length === 0) {
    return "Encara no tenim la ubicació de cap parada, per això no es pot mostrar el mapa. Les tens totes a la llista.";
  }
  return senseUbicacio.value === 1
    ? "1 parada no surt al mapa perquè no en tenim la ubicació. La tens a la llista."
    : `${senseUbicacio.value} parades no surten al mapa perquè no en tenim la ubicació. Les tens a la llista.`;
});

function nomTipus(parada) {
  if (props.nomDe) {
    return props.nomDe(parada);
  }
  return props.tipus[parada.tipus] ?? parada.tipus;
}

// El contingut de la finestra es construeix amb nodes de text perquè l'adreça
// l'escriu l'usuari i no s'ha d'interpretar com a HTML.
function contingutFinestra(parada) {
  const element = document.createElement("div");
  const titol = document.createElement("strong");
  titol.textContent = `${parada.ordre}. ${nomTipus(parada)}`;
  const lloc = document.createElement("span");
  lloc.textContent = props.llocDe(parada);
  element.append(titol, document.createElement("br"), lloc);
  return element;
}

function marcador({ parada, latitud, longitud }) {
  const icona = L.divIcon({
    className: `marcador-parada marcador-${parada.tipus}`,
    html: `<span>${Number(parada.ordre)}</span>`,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -16],
  });
  return L.marker([latitud, longitud], {
    icon: icona,
    title: `Parada ${parada.ordre}: ${nomTipus(parada)}`,
    alt: `Parada ${parada.ordre}`,
  }).bindPopup(contingutFinestra(parada));
}

function dibuixaParades() {
  capaParades.clearLayers();
  const punts = paradesAmbUbicacio.value;
  if (punts.length === 0) {
    return;
  }

  // El recorregut pels carrers que retorna l'API. Si no n'hi ha, només es
  // mostren les parades numerades: les línies rectes farien semblar que és el
  // camí que cal seguir.
  const recorregut = puntsRecorregut.value;
  if (recorregut) {
    L.polyline(recorregut, {
      className: "recorregut-ruta",
      color: "#980000",
      weight: 4,
      opacity: 0.8,
      interactive: false,
    }).addTo(capaParades);
  }
  punts.forEach((punt) => marcador(punt).addTo(capaParades));

  const limits = L.latLngBounds(punts.map(({ latitud, longitud }) => [latitud, longitud]));
  if (recorregut) {
    limits.extend(L.latLngBounds(recorregut));
  }
  mapa.fitBounds(limits, { padding: [32, 32], maxZoom: ZOOM_MAXIM_AJUST });
}

function creaMapa() {
  mapa = L.map(contenidor.value, { scrollWheelZoom: false });
  L.tileLayer(URL_MAPA_BASE, { attribution: ATRIBUCIO, maxZoom: 19 }).addTo(mapa);
  capaParades = L.layerGroup().addTo(mapa);
}

function destrueixMapa() {
  mapa?.remove();
  mapa = null;
  capaParades = null;
}

// El contenidor només existeix quan hi ha alguna parada amb ubicació; el mapa
// es crea, s'actualitza o es destrueix quan canvien les parades.
watch(
  [paradesAmbUbicacio, puntsRecorregut],
  async ([punts]) => {
    await nextTick();
    if (punts.length === 0 || !contenidor.value) {
      destrueixMapa();
      return;
    }
    if (!mapa) {
      creaMapa();
    }
    dibuixaParades();
  },
  { immediate: true, flush: "post" },
);

onBeforeUnmount(destrueixMapa);
</script>

<template>
  <section v-if="parades.length" class="mapa-parades" aria-label="Mapa de la ruta">
    <div
      v-if="paradesAmbUbicacio.length"
      ref="contenidor"
      class="mapa"
      data-testid="mapa-parades"
      role="region"
      :aria-label="etiqueta"
    ></div>
    <p v-if="resumRecorregut" class="resum-recorregut" data-testid="resum-recorregut">
      <span v-if="resumRecorregut.distancia">
        Distància: <strong>{{ resumRecorregut.distancia }}</strong>
      </span>
      <span v-if="resumRecorregut.durada">
        Temps estimat: <strong>{{ resumRecorregut.durada }}</strong>
      </span>
    </p>
    <p v-if="avis" class="avis-mapa" role="note">{{ avis }}</p>
    <p v-if="avisRecorregut" class="avis-mapa avis-recorregut" role="note">
      {{ avisRecorregut }}
    </p>
  </section>
</template>

<style scoped>
.mapa-parades {
  margin: 0 0 1.5rem;
}

.mapa {
  height: clamp(260px, 45vh, 420px);
  border: 1px solid #dfd1bd;
  border-radius: 0.75rem;
  overflow: hidden;
  /* Leaflet fa servir z-index alts: es limiten al mapa perquè no tapin la capçalera. */
  isolation: isolate;
}

.resum-recorregut {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 1.25rem;
  margin: 0.75rem 0 0;
  color: #4a3f36;
  font-size: 0.95rem;
}

.resum-recorregut:empty {
  display: none;
}

.avis-mapa {
  margin: 0.75rem 0 0;
  padding: 0.75rem 1rem;
  border: 1px solid #e6d3a8;
  border-radius: 0.55rem;
  color: #5c4a1f;
  background: #fbf3df;
  font-size: 0.9rem;
}

/* Les icones les crea Leaflet fora de l'abast dels estils amb scope. */
:deep(.marcador-parada) {
  display: grid;
  border: 2px solid #fff;
  border-radius: 999px;
  place-items: center;
  color: #fff;
  background: #980000;
  box-shadow: 0 1px 4px rgb(0 0 0 / 35%);
  font-weight: 800;
}

:deep(.marcador-lliurament) {
  background: #1d5a36;
}
</style>
