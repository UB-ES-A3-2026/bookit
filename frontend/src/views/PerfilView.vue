<script setup>
import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import LayoutCompte from "../components/LayoutCompte.vue";
import LayoutRol from "../components/LayoutRol.vue";
import {
  canviaContrasenya,
  editaPerfil,
  editaUbicacioBiblioteca,
  esborraCompte,
  obtePerfil,
  obteUbicacioBiblioteca,
} from "../services/compte.js";
import { useComandaStore } from "../stores/comanda.js";
import { useSessioStore } from "../stores/sessio.js";

// El meu perfil (US31-T6). Contracte a docs/api-compte.md.
// Els usuaris lectors hi editen les seves dades i canvien la contrasenya; les
// biblioteques hi canvien la ubicació i la contrasenya, i els repartidors només
// la contrasenya.

const sessio = useSessioStore();
const comanda = useComandaStore();
const router = useRouter();
const esUsuari = computed(() => sessio.rol === "usuari");
const esBiblioteca = computed(() => sessio.rol === "biblioteca");
const layout = computed(() => (esUsuari.value ? LayoutCompte : LayoutRol));
const apartat = computed(() => (esUsuari.value ? "El meu perfil" : "El meu compte"));

const CAMPS_PERFIL = ["nom", "adreca", "num_carnet"];
const ETIQUETES = {
  nom: "Nom i cognoms",
  adreca: "Adreça",
  num_carnet: "Número de carnet de biblioteca",
};

const MISSATGES = {
  perfilDesat: "Has desat el perfil.",
  senseCanvis: "No has canviat cap dada.",
  errorCarrega: "No s'ha pogut carregar el perfil. Torna-ho a provar.",
  errorDesar: "No s'ha pogut desar el perfil. Torna-ho a provar.",
  errorContrasenya: "No s'ha pogut canviar la contrasenya. Torna-ho a provar.",
  noCoincideixen: "Les contrasenyes no coincideixen.",
  obligatori: "Aquest camp és obligatori.",
  errorEsborrar: "No s'ha pogut esborrar el compte. Torna-ho a provar.",
  errorCarregaUbicacio: "No s'ha pogut carregar la ubicació. Torna-ho a provar.",
  errorDesarUbicacio: "No s'ha pogut desar la ubicació. Torna-ho a provar.",
  ubicacioDesada: "Has desat la ubicació de la biblioteca.",
  senseCoordenades:
    "Hem desat l'adreça, però no l'hem trobat al mapa. Revisa-la perquè els repartidors puguin arribar-hi.",
};

// Perfil
const perfil = ref(null);
const carregant = ref(false);
const errorCarrega = ref("");
const formulariPerfil = reactive({ nom: "", adreca: "", num_carnet: "" });
const errorsPerfil = reactive({ nom: "", adreca: "", num_carnet: "" });
const desantPerfil = ref(false);
const avisPerfil = ref("");
const errorPerfil = ref("");

function omplePerfil(dades) {
  perfil.value = dades;
  for (const camp of CAMPS_PERFIL) {
    formulariPerfil[camp] = dades[camp] ?? "";
  }
}

async function carregaPerfil() {
  carregant.value = true;
  errorCarrega.value = "";
  try {
    omplePerfil(await obtePerfil());
  } catch {
    errorCarrega.value = MISSATGES.errorCarrega;
  } finally {
    carregant.value = false;
  }
}

function netejaPerfil() {
  avisPerfil.value = "";
  errorPerfil.value = "";
  for (const camp of CAMPS_PERFIL) {
    errorsPerfil[camp] = "";
  }
}

function primerMissatge(valor) {
  return Array.isArray(valor) ? valor[0] : valor;
}

async function desaPerfil() {
  netejaPerfil();

  const canvis = {};
  for (const camp of CAMPS_PERFIL) {
    const valor = formulariPerfil[camp].trim();
    if (!valor) {
      errorsPerfil[camp] = MISSATGES.obligatori;
    } else if (valor !== (perfil.value[camp] ?? "")) {
      canvis[camp] = valor;
    }
  }
  if (CAMPS_PERFIL.some((camp) => errorsPerfil[camp])) {
    return;
  }
  if (Object.keys(canvis).length === 0) {
    avisPerfil.value = MISSATGES.senseCanvis;
    return;
  }

  desantPerfil.value = true;
  try {
    const dades = await editaPerfil(canvis);
    omplePerfil(dades);
    sessio.actualitzarUsuari(dades);
    avisPerfil.value = MISSATGES.perfilDesat;
  } catch (error) {
    const dades = error.response?.status === 400 ? error.response.data : null;
    const ambCamp = dades && CAMPS_PERFIL.filter((camp) => dades[camp]);
    if (ambCamp?.length) {
      for (const camp of ambCamp) {
        errorsPerfil[camp] = primerMissatge(dades[camp]);
      }
    } else {
      errorPerfil.value = primerMissatge(dades?.detail) || MISSATGES.errorDesar;
    }
  } finally {
    desantPerfil.value = false;
  }
}

// Ubicació de la biblioteca
const CAMPS_UBICACIO = ["carrer", "numero_porta"];
const ubicacio = ref(null);
const carregantUbicacio = ref(false);
const errorCarregaUbicacio = ref("");
const formulariUbicacio = reactive({ carrer: "", numero_porta: "" });
const errorsUbicacio = reactive({ carrer: "", numero_porta: "" });
const desantUbicacio = ref(false);
const avisUbicacio = ref("");
const alertaUbicacio = ref("");
const errorUbicacio = ref("");

function ompleUbicacio(dades) {
  ubicacio.value = dades;
  for (const camp of CAMPS_UBICACIO) {
    formulariUbicacio[camp] = dades[camp] ?? "";
  }
}

async function carregaUbicacio() {
  carregantUbicacio.value = true;
  errorCarregaUbicacio.value = "";
  try {
    ompleUbicacio(await obteUbicacioBiblioteca());
  } catch {
    errorCarregaUbicacio.value = MISSATGES.errorCarregaUbicacio;
  } finally {
    carregantUbicacio.value = false;
  }
}

function netejaUbicacio() {
  avisUbicacio.value = "";
  alertaUbicacio.value = "";
  errorUbicacio.value = "";
  errorsUbicacio.carrer = "";
  errorsUbicacio.numero_porta = "";
}

async function desaUbicacio() {
  netejaUbicacio();

  const canvis = {};
  for (const camp of CAMPS_UBICACIO) {
    const valor = formulariUbicacio[camp].trim();
    if (valor !== (ubicacio.value[camp] ?? "")) {
      canvis[camp] = valor;
    }
  }
  if (!formulariUbicacio.carrer.trim()) {
    errorsUbicacio.carrer = MISSATGES.obligatori;
    return;
  }
  if (Object.keys(canvis).length === 0) {
    avisUbicacio.value = MISSATGES.senseCanvis;
    return;
  }

  desantUbicacio.value = true;
  try {
    const dades = await editaUbicacioBiblioteca(canvis);
    ompleUbicacio(dades);
    if (dades.latitud === null || dades.longitud === null) {
      alertaUbicacio.value = MISSATGES.senseCoordenades;
    } else {
      avisUbicacio.value = MISSATGES.ubicacioDesada;
    }
  } catch (error) {
    const dades = error.response?.status === 400 ? error.response.data : null;
    const ambCamp = dades && CAMPS_UBICACIO.filter((camp) => dades[camp]);
    if (ambCamp?.length) {
      for (const camp of ambCamp) {
        errorsUbicacio[camp] = primerMissatge(dades[camp]);
      }
    } else {
      errorUbicacio.value = primerMissatge(dades?.detail) || MISSATGES.errorDesarUbicacio;
    }
  } finally {
    desantUbicacio.value = false;
  }
}

// Contrasenya
const formulariContrasenya = reactive({ actual: "", nova: "", repeticio: "" });
const errorsContrasenya = reactive({ actual: "", nova: "", repeticio: "" });
const desantContrasenya = ref(false);
const avisContrasenya = ref("");
const errorContrasenya = ref("");

function netejaContrasenya() {
  avisContrasenya.value = "";
  errorContrasenya.value = "";
  errorsContrasenya.actual = "";
  errorsContrasenya.nova = "";
  errorsContrasenya.repeticio = "";
}

async function desaContrasenya() {
  netejaContrasenya();

  for (const camp of ["actual", "nova", "repeticio"]) {
    if (!formulariContrasenya[camp]) {
      errorsContrasenya[camp] = MISSATGES.obligatori;
    }
  }
  if (
    formulariContrasenya.nova &&
    formulariContrasenya.repeticio &&
    formulariContrasenya.nova !== formulariContrasenya.repeticio
  ) {
    errorsContrasenya.repeticio = MISSATGES.noCoincideixen;
  }
  if (errorsContrasenya.actual || errorsContrasenya.nova || errorsContrasenya.repeticio) {
    return;
  }

  desantContrasenya.value = true;
  try {
    const resposta = await canviaContrasenya(
      formulariContrasenya.actual,
      formulariContrasenya.nova,
    );
    formulariContrasenya.actual = "";
    formulariContrasenya.nova = "";
    formulariContrasenya.repeticio = "";
    avisContrasenya.value = resposta.detail;
  } catch (error) {
    const dades = error.response?.status === 400 ? error.response.data : null;
    if (dades?.contrasenya_actual || dades?.contrasenya_nova) {
      errorsContrasenya.actual = primerMissatge(dades.contrasenya_actual) ?? "";
      errorsContrasenya.nova = Array.isArray(dades.contrasenya_nova)
        ? dades.contrasenya_nova.join(" ")
        : (dades.contrasenya_nova ?? "");
    } else {
      errorContrasenya.value = MISSATGES.errorContrasenya;
    }
  } finally {
    desantContrasenya.value = false;
  }
}

// Esborrar el compte (US31-T7)
const confirmantEsborrat = ref(false);
const contrasenyaEsborrat = ref("");
const errorCampEsborrat = ref("");
const errorEsborrat = ref("");
const esborrant = ref(false);
const campContrasenyaEsborrat = ref(null);

async function obreEsborrat() {
  confirmantEsborrat.value = true;
  await nextTick();
  campContrasenyaEsborrat.value?.focus();
}

function cancellaEsborrat() {
  confirmantEsborrat.value = false;
  contrasenyaEsborrat.value = "";
  errorCampEsborrat.value = "";
  errorEsborrat.value = "";
}

async function confirmaEsborrat() {
  errorCampEsborrat.value = "";
  errorEsborrat.value = "";
  if (!contrasenyaEsborrat.value) {
    errorCampEsborrat.value = MISSATGES.obligatori;
    return;
  }

  esborrant.value = true;
  try {
    await esborraCompte(contrasenyaEsborrat.value);
  } catch (error) {
    const status = error.response?.status;
    const dades = error.response?.data;
    if (status === 400 && dades?.contrasenya) {
      errorCampEsborrat.value = primerMissatge(dades.contrasenya);
    } else if (status === 409 && dades?.detail) {
      errorEsborrat.value = dades.detail;
    } else {
      errorEsborrat.value = MISSATGES.errorEsborrar;
    }
    esborrant.value = false;
    return;
  }

  // El compte ja no existeix: es buida la cistella desada en aquest navegador i es
  // tanca la sessió.
  comanda.buidar();
  sessio.tancarSessio();
  await router.push({ name: "home" });
}

onMounted(() => {
  if (esUsuari.value) {
    carregaPerfil();
  } else if (esBiblioteca.value) {
    carregaUbicacio();
  }
});
</script>

<template>
  <component
    :is="layout"
    titol="El meu perfil"
    :apartat="apartat"
    descripcio="Consulta i canvia les dades del teu compte."
  >
    <div class="perfil-contingut">
      <section v-if="esUsuari" class="targeta" aria-labelledby="titol-dades">
        <h2 id="titol-dades">Les meves dades</h2>

        <p v-if="carregant" class="estat" role="status">Carregant el perfil...</p>

        <div v-else-if="errorCarrega" class="estat" role="alert">
          <p>{{ errorCarrega }}</p>
          <button type="button" class="secondary-button" @click="carregaPerfil">
            Tornar-ho a provar
          </button>
        </div>

        <form v-else-if="perfil" novalidate @submit.prevent="desaPerfil">
          <div class="form-field">
            <label for="perfil-correu">Correu electrònic</label>
            <input id="perfil-correu" :value="perfil.correu" type="email" readonly />
            <p class="ajuda">El correu no es pot canviar.</p>
          </div>

          <div v-for="camp in CAMPS_PERFIL" :key="camp" class="form-field">
            <label :for="`perfil-${camp}`">{{ ETIQUETES[camp] }}</label>
            <input
              :id="`perfil-${camp}`"
              v-model="formulariPerfil[camp]"
              type="text"
              :inputmode="camp === 'num_carnet' ? 'numeric' : undefined"
              :aria-invalid="errorsPerfil[camp] ? 'true' : 'false'"
              :aria-describedby="errorsPerfil[camp] ? `error-perfil-${camp}` : undefined"
              :disabled="desantPerfil"
            />
            <p v-if="errorsPerfil[camp]" :id="`error-perfil-${camp}`" class="field-error">
              {{ errorsPerfil[camp] }}
            </p>
          </div>

          <p v-if="errorPerfil" class="form-error" role="alert">{{ errorPerfil }}</p>
          <p v-if="avisPerfil" class="form-success" role="status">{{ avisPerfil }}</p>

          <div class="form-actions">
            <button type="submit" class="primary-button" :disabled="desantPerfil">
              {{ desantPerfil ? "Desant..." : "Desar els canvis" }}
            </button>
          </div>
        </form>
      </section>

      <section v-if="esBiblioteca" class="targeta" aria-labelledby="titol-ubicacio">
        <h2 id="titol-ubicacio">Ubicació de la biblioteca</h2>

        <p v-if="carregantUbicacio" class="estat" role="status">Carregant la ubicació...</p>

        <div v-else-if="errorCarregaUbicacio" class="estat" role="alert">
          <p>{{ errorCarregaUbicacio }}</p>
          <button type="button" class="secondary-button" @click="carregaUbicacio">
            Tornar-ho a provar
          </button>
        </div>

        <form v-else-if="ubicacio" novalidate @submit.prevent="desaUbicacio">
          <p class="ajuda ajuda-formulari">
            Els repartidors recullen i tornen els llibres en aquesta adreça de {{ ubicacio.nom }}.
          </p>

          <div class="form-field">
            <label for="ubicacio-carrer">Carrer</label>
            <input
              id="ubicacio-carrer"
              v-model="formulariUbicacio.carrer"
              type="text"
              autocomplete="address-line1"
              :aria-invalid="errorsUbicacio.carrer ? 'true' : 'false'"
              :aria-describedby="errorsUbicacio.carrer ? 'error-ubicacio-carrer' : undefined"
              :disabled="desantUbicacio"
            />
            <p v-if="errorsUbicacio.carrer" id="error-ubicacio-carrer" class="field-error">
              {{ errorsUbicacio.carrer }}
            </p>
          </div>

          <div class="form-field">
            <label for="ubicacio-numero_porta">Número</label>
            <input
              id="ubicacio-numero_porta"
              v-model="formulariUbicacio.numero_porta"
              type="text"
              :aria-invalid="errorsUbicacio.numero_porta ? 'true' : 'false'"
              :aria-describedby="
                errorsUbicacio.numero_porta ? 'error-ubicacio-numero_porta' : undefined
              "
              :disabled="desantUbicacio"
            />
            <p
              v-if="errorsUbicacio.numero_porta"
              id="error-ubicacio-numero_porta"
              class="field-error"
            >
              {{ errorsUbicacio.numero_porta }}
            </p>
          </div>

          <p v-if="errorUbicacio" class="form-error" role="alert">{{ errorUbicacio }}</p>
          <p v-if="alertaUbicacio" class="form-error" role="alert">{{ alertaUbicacio }}</p>
          <p v-if="avisUbicacio" class="form-success" role="status">{{ avisUbicacio }}</p>

          <div class="form-actions">
            <button type="submit" class="primary-button" :disabled="desantUbicacio">
              {{ desantUbicacio ? "Desant..." : "Desar la ubicació" }}
            </button>
          </div>
        </form>
      </section>

      <section class="targeta" aria-labelledby="titol-contrasenya">
        <h2 id="titol-contrasenya">Canviar la contrasenya</h2>
        <p v-if="!esUsuari && sessio.usuari?.correu" class="ajuda">
          Compte: {{ sessio.usuari.correu }}
        </p>

        <form novalidate @submit.prevent="desaContrasenya">
          <div class="form-field">
            <label for="contrasenya-actual">Contrasenya actual</label>
            <input
              id="contrasenya-actual"
              v-model="formulariContrasenya.actual"
              type="password"
              autocomplete="current-password"
              :aria-invalid="errorsContrasenya.actual ? 'true' : 'false'"
              :aria-describedby="errorsContrasenya.actual ? 'error-contrasenya-actual' : undefined"
              :disabled="desantContrasenya"
            />
            <p v-if="errorsContrasenya.actual" id="error-contrasenya-actual" class="field-error">
              {{ errorsContrasenya.actual }}
            </p>
          </div>

          <div class="form-field">
            <label for="contrasenya-nova">Contrasenya nova</label>
            <input
              id="contrasenya-nova"
              v-model="formulariContrasenya.nova"
              type="password"
              autocomplete="new-password"
              :aria-invalid="errorsContrasenya.nova ? 'true' : 'false'"
              :aria-describedby="errorsContrasenya.nova ? 'error-contrasenya-nova' : undefined"
              :disabled="desantContrasenya"
            />
            <p v-if="errorsContrasenya.nova" id="error-contrasenya-nova" class="field-error">
              {{ errorsContrasenya.nova }}
            </p>
          </div>

          <div class="form-field">
            <label for="contrasenya-repeticio">Repeteix la contrasenya nova</label>
            <input
              id="contrasenya-repeticio"
              v-model="formulariContrasenya.repeticio"
              type="password"
              autocomplete="new-password"
              :aria-invalid="errorsContrasenya.repeticio ? 'true' : 'false'"
              :aria-describedby="
                errorsContrasenya.repeticio ? 'error-contrasenya-repeticio' : undefined
              "
              :disabled="desantContrasenya"
            />
            <p
              v-if="errorsContrasenya.repeticio"
              id="error-contrasenya-repeticio"
              class="field-error"
            >
              {{ errorsContrasenya.repeticio }}
            </p>
          </div>

          <p v-if="errorContrasenya" class="form-error" role="alert">{{ errorContrasenya }}</p>
          <p v-if="avisContrasenya" class="form-success" role="status">{{ avisContrasenya }}</p>

          <div class="form-actions">
            <button type="submit" class="primary-button" :disabled="desantContrasenya">
              {{ desantContrasenya ? "Desant..." : "Canviar la contrasenya" }}
            </button>
          </div>
        </form>
      </section>

      <section v-if="esUsuari" class="targeta targeta-perill" aria-labelledby="titol-esborrar">
        <h2 id="titol-esborrar">Esborrar el compte</h2>
        <p class="text-perill">
          S'esborraran les teves dades personals, les adreces i la llista d'espera, i no
          podràs tornar a iniciar sessió amb aquest compte. Les biblioteques conserven
          l'historial de les comandes i els préstecs, sense la teva adreça. No es pot desfer.
        </p>

        <button
          v-if="!confirmantEsborrat"
          type="button"
          class="danger-button"
          @click="obreEsborrat"
        >
          Esborrar el meu compte
        </button>

        <form v-else novalidate class="confirmacio-esborrat" @submit.prevent="confirmaEsborrat">
          <div class="form-field">
            <label for="contrasenya-esborrat">Escriu la teva contrasenya per confirmar-ho</label>
            <input
              id="contrasenya-esborrat"
              ref="campContrasenyaEsborrat"
              v-model="contrasenyaEsborrat"
              type="password"
              autocomplete="current-password"
              :aria-invalid="errorCampEsborrat ? 'true' : 'false'"
              :aria-describedby="errorCampEsborrat ? 'error-contrasenya-esborrat' : undefined"
              :disabled="esborrant"
            />
            <p v-if="errorCampEsborrat" id="error-contrasenya-esborrat" class="field-error">
              {{ errorCampEsborrat }}
            </p>
          </div>

          <p v-if="errorEsborrat" class="form-error" role="alert">{{ errorEsborrat }}</p>

          <div class="form-actions">
            <button type="submit" class="danger-button danger-button--fort" :disabled="esborrant">
              {{ esborrant ? "Esborrant..." : "Esborrar definitivament" }}
            </button>
            <button
              type="button"
              class="secondary-button"
              :disabled="esborrant"
              @click="cancellaEsborrat"
            >
              Cancel·lar
            </button>
          </div>
        </form>
      </section>
    </div>
  </component>
</template>

<style scoped>
.perfil-contingut {
  display: grid;
  gap: 1.25rem;
  max-width: 40rem;
  padding-bottom: 2.5rem;
}

.targeta {
  padding: 1.5rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.85rem;
  background: #fffdf8;
  box-shadow: 0 0.5rem 1.5rem rgb(72 40 20 / 6%);
}

.targeta h2 {
  margin: 0 0 1rem;
  padding-bottom: 0.75rem;
  border-bottom: 1px solid #dfd1bd;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.25rem;
}

.form-field {
  margin-bottom: 0.9rem;
}

.form-field label {
  display: block;
  margin-bottom: 0.35rem;
  font-size: 0.9rem;
  font-weight: 700;
}

.form-field input {
  width: 100%;
  padding: 0.75rem 0.85rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.5rem;
  box-sizing: border-box;
  color: #241914;
  background: #fff;
  font: inherit;
}

.form-field input:focus {
  outline: 2px solid #980000;
  outline-offset: 1px;
}

.form-field input[readonly] {
  color: #5d514b;
  background: #f4ede2;
}

.form-field input[aria-invalid="true"] {
  border-color: #870000;
}

.ajuda {
  margin: 0.3rem 0 0;
  color: #5d514b;
  font-size: 0.8rem;
}

.ajuda-formulari {
  margin: 0 0 1rem;
}

.field-error {
  margin: 0.25rem 0 0;
  color: #870000;
  font-size: 0.8rem;
}

.form-error,
.form-success,
.estat {
  margin: 0 0 1rem;
  padding: 0.75rem 0.9rem;
  border-radius: 0.5rem;
}

.form-error {
  border: 1px solid #ead8cf;
  color: #870000;
  background: #fff6f3;
}

.form-success {
  border: 1px solid #cfe3d2;
  color: #1f5a2b;
  background: #f3faf4;
}

.estat p {
  margin: 0 0 0.75rem;
}

.form-actions {
  display: flex;
  gap: 0.75rem;
}

.primary-button,
.secondary-button {
  padding: 0.7rem 1rem;
  border: 0;
  border-radius: 0.55rem;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

.primary-button {
  color: #fff;
  background: #980000;
}

.primary-button:hover,
.primary-button:focus-visible {
  background: #720000;
}

.secondary-button {
  border: 1px solid #dfd1bd;
  color: #241914;
  background: #fff;
}

.targeta-perill {
  border-color: #ead8cf;
}

.text-perill {
  margin: 0 0 1rem;
  color: #5d514b;
}

.danger-button {
  padding: 0.7rem 1rem;
  border: 1px solid #ead8cf;
  border-radius: 0.55rem;
  color: #870000;
  background: #fffdf9;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

.danger-button--fort {
  border-color: #870000;
  color: #fff;
  background: #870000;
}

.primary-button:disabled,
.secondary-button:disabled,
.danger-button:disabled {
  cursor: wait;
  opacity: 0.7;
}
</style>
