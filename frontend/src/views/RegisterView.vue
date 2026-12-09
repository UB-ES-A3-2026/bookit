<script setup>
import axios from "axios";

import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useSessioStore } from "../stores/sessio.js";
import bibliotecaImage from "../assets/biblioteca.jpg";
import {
  esCorreuValid,
  esDniNieValid,
  esMatriculaValida,
  esNumSeguretatSocialValid,
  esTelefonValid,
} from "../utils/validacions";

const router = useRouter();
const route = useRoute();
const sessio = useSessioStore();
// Adreça del backend. Amb Docker la defineix el docker-compose.yml; amb
// `npm run dev` es pot canviar en un fitxer frontend/.env.local.
const apiUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

const tipusComptes = [
  { valor: "lector", etiqueta: "Lector" },
  { valor: "repartidor", etiqueta: "Repartidor" },
  {
    valor: "biblioteca",
    etiqueta: "Biblioteca",
  },
];

const tipusCompte = ref("lector");

function seleccionaTipus(valor) {
  tipusCompte.value = valor;
}

const tipusVehicles = [
  { valor: "bici", etiqueta: "Bicicleta" },
  { valor: "moto", etiqueta: "Moto" },
  { valor: "cotxe", etiqueta: "Cotxe" },
];

const formulariRepartidor = reactive({
  correu: "",
  nom: "",
  cognoms: "",
  dni: "",
  telefon: "",
  vehicle: "",
  matricula: "",
  numSeguretatSocial: "",
  contrasenya: "",
  confirmarContrasenya: "",
});

// La matrícula només es demana per a moto i cotxe. Si es canvia a bicicleta,
// s'esborra la que s'hagués escrit perquè no s'enviï.
const demanaMatricula = computed(() =>
  ["moto", "cotxe"].includes(formulariRepartidor.vehicle),
);

watch(demanaMatricula, (calMatricula) => {
  if (!calMatricula) {
    formulariRepartidor.matricula = "";
    errorsRepartidor.matricula = "";
  }
});

const errorsRepartidor = reactive({
  correu: "",
  nom: "",
  cognoms: "",
  dni: "",
  telefon: "",
  vehicle: "",
  matricula: "",
  numSeguretatSocial: "",
  contrasenya: "",
  confirmarContrasenya: "",
});

// Comprovacions de format dels camps que en tenen. Cada una retorna el
// missatge d'error, o un text buit si el valor és correcte.
const formatsRepartidor = {
  correu: (valor) =>
    esCorreuValid(valor)
      ? ""
      : "El correu ha de ser una adreça vàlida (ex. usuari@exemple.cat).",
  dni: (valor) =>
    esDniNieValid(valor)
      ? ""
      : "El DNI/NIE no és vàlid. Revisa el número i la lletra (ex. 12345678Z).",
  telefon: (valor) =>
    esTelefonValid(valor)
      ? ""
      : "El telèfon ha de tenir 9 xifres (ex. 600 000 000).",
  matricula: (valor) =>
    esMatriculaValida(valor)
      ? ""
      : "La matrícula ha de tenir 4 xifres i 3 lletres (ex. 1234 BCD).",
  numSeguretatSocial: (valor) =>
    esNumSeguretatSocialValid(valor)
      ? ""
      : "El número de la Seguretat Social ha de tenir 12 xifres.",
  confirmarContrasenya: (valor) =>
    valor === formulariRepartidor.contrasenya
      ? ""
      : "Les contrasenyes no coincideixen.",
};

function netejaErrorRepartidor(camp) {
  errorsRepartidor[camp] = "";
  errorGeneral.value = "";
}

function validaCampRepartidor(camp) {
  const valor = formulariRepartidor[camp];

  if (!valor.trim()) {
    errorsRepartidor[camp] = "Aquest camp és obligatori.";
    return false;
  }

  const comprovaFormat = formatsRepartidor[camp];
  errorsRepartidor[camp] = comprovaFormat ? comprovaFormat(valor) : "";
  return errorsRepartidor[camp] === "";
}

// Es validen tots els camps perquè es vegin tots els errors alhora. La
// matrícula només es valida quan es demana (moto i cotxe).
function validaFormulariRepartidor() {
  const camps = Object.keys(formulariRepartidor).filter(
    (camp) => camp !== "matricula" || demanaMatricula.value,
  );
  const resultats = camps.map((camp) => validaCampRepartidor(camp));
  return resultats.every(Boolean);
}

const formulari = reactive({
  correu: "",
  nom: "",
  adreca: "",
  numCarnet: "",
  contrasenya: "",
  confirmarContrasenya: "",
});

const formulariBiblioteca = reactive({
  correuOficial: "",
  nom: "",
  dniNie: "",
});

const errors = reactive({
  correu: "",
  nom: "",
  adreca: "",
  numCarnet: "",
  contrasenya: "",
  confirmarContrasenya: "",
});

const errorGeneral = ref("");
const errorBiblioteca = ref("");
const registreBibliotecaEnviat = ref(false);
const enviant = ref(false);

if (route.query.missatge === "Validació incompleta") {
  errorGeneral.value = route.query.missatge;
}

function tornaInici() {
  router.push({ name: "home" });
}

// El lector inicia sessió amb els tokens i el perfil retornats pel registre.
// El repartidor va a la pantalla de confirmació perquè el seu compte queda
// pendent de validació.
function registreCorrecte(dadesResposta) {
  if (tipusCompte.value === "repartidor") {
    router.push({
      name: "registre-confirmacio",
      state: { nom: formulariRepartidor.nom.trim() },
    });
    return;
  }

  const { access, refresh, ...usuari } = dadesResposta ?? {};
  if (!access || !refresh || usuari.rol !== "usuari") {
    throw new Error("La resposta del registre no conté la sessió esperada.");
  }

  sessio.iniciarSessio({
    accessToken: access,
    refreshToken: refresh,
    usuari,
    rol: usuari.rol,
  });

  router.push({ name: "home" });
}

function netejaError(camp) {
  errors[camp] = "";
  errorGeneral.value = "";
}

function netejaErrors() {
  Object.keys(errors).forEach((camp) => {
    errors[camp] = "";
  });
  errorGeneral.value = "";
  errorBiblioteca.value = "";
}

function validaFormulariBiblioteca() {
  const correu = formulariBiblioteca.correuOficial.trim();
  const nom = formulariBiblioteca.nom.trim();
  const dniNie = formulariBiblioteca.dniNie.trim();
  const correuValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correu);

  if (!correu || !nom || !dniNie || !correuValid) {
    errorBiblioteca.value =
      "Algún dels camps no és vàlid o no s'ha introduït, torna a intentar-ho";
    return false;
  }

  errorBiblioteca.value = "";
  return true;
}

function validaCamp(camp) {
  errors[camp] = "";

  if (!formulari[camp].trim()) {
    // Mateix text que el backend (docs/api-registre.md).
    errors[camp] = "Aquest camp és obligatori.";
    return false;
  }

  // Qualsevol correu amb el format text@domini.extensió (no només Gmail).
  // La validació completa la fa el backend.
  if (
    camp === "correu" &&
    !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formulari.correu.trim())
  ) {
    errors.correu =
      "El correu ha de ser una adreça vàlida (ex. usuari@exemple.cat).";
    return false;
  }

  if (
    camp === "confirmarContrasenya" &&
    formulari.contrasenya !== formulari.confirmarContrasenya
  ) {
    errors.confirmarContrasenya = "Les contrasenyes no coincideixen.";
    return false;
  }

  return true;
}

function validaFormulari() {
  const camps = [
    "correu",
    "nom",
    "adreca",
    "numCarnet",
    "contrasenya",
    "confirmarContrasenya",
  ];

  // Es validen tots els camps (no només fins al primer error) perquè es vegin
  // tots els errors alhora. La redirecció es fa a enviaFormulari, quan el
  // backend confirma el registre.
  const resultats = camps.map((camp) => validaCamp(camp));
  return resultats.every(Boolean);
}

// Correspondència entre els camps de l'API i els del formulari de cada tipus.
const campsApiLector = {
  correu: "correu",
  nom: "nom",
  adreca: "adreca",
  num_carnet: "numCarnet",
  contrasenya: "contrasenya",
};

const campsApiRepartidor = {
  correu: "correu",
  nom: "nom",
  cognoms: "cognoms",
  dni: "dni",
  telefon: "telefon",
  vehicle: "vehicle",
  matricula: "matricula",
  num_seguretat_social: "numSeguretatSocial",
  contrasenya: "contrasenya",
};

// Posa cada missatge del backend sota el seu camp. Si cap missatge correspon a
// un camp del formulari, es mostra un error general.
function assignaErrorsBackend(errorsBackend, mapatgeCamps, errorsFormulari) {
  let errorAssignat = false;

  Object.entries(errorsBackend).forEach(([camp, missatges]) => {
    const campFormulari = mapatgeCamps[camp];

    if (!campFormulari || !Array.isArray(missatges)) {
      return;
    }

    errorsFormulari[campFormulari] = missatges.join(" ");
    errorAssignat = true;
  });

  if (!errorAssignat) {
    errorGeneral.value =
      "No s'ha pogut completar el registre. Revisa les dades i torna-ho a provar.";
  }
}

// Envia les dades a l'API. Si el backend respon amb errors de validació (400),
// es mostren sota cada camp; qualsevol altre error es mostra com a general.
async function enviaRegistre(url, dades, mapatgeCamps, errorsFormulari) {
  enviant.value = true;

  try {
    const resposta = await axios.post(url, dades);
    registreCorrecte(resposta.data);
  } catch (error) {
    if (error.response?.status === 400 && error.response.data) {
      assignaErrorsBackend(error.response.data, mapatgeCamps, errorsFormulari);
    } else {
      errorGeneral.value =
        "No s'ha pogut completar el registre. Torna-ho a provar més tard.";
    }
  } finally {
    enviant.value = false;
  }
}

// Dades del repartidor tal com les espera l'API (docs/api-registre-repartidor.md).
// La confirmació de la contrasenya només es comprova aquí, i la matrícula
// només s'envia amb moto o cotxe.
function dadesRegistreRepartidor() {
  const dades = {
    nom: formulariRepartidor.nom,
    cognoms: formulariRepartidor.cognoms,
    correu: formulariRepartidor.correu,
    dni: formulariRepartidor.dni,
    telefon: formulariRepartidor.telefon,
    vehicle: formulariRepartidor.vehicle,
    num_seguretat_social: formulariRepartidor.numSeguretatSocial,
    contrasenya: formulariRepartidor.contrasenya,
  };

  if (demanaMatricula.value) {
    dades.matricula = formulariRepartidor.matricula;
  }

  return dades;
}

async function enviaFormulari() {
  netejaErrors();

  if (tipusCompte.value === "biblioteca") {
    if (!validaFormulariBiblioteca()) {
      return;
    }

    enviant.value = true;

    try {
      await axios.post(`${apiUrl}/api/auth/register/biblioteca/`, {
        nom: formulariBiblioteca.nom.trim(),
        correu: formulariBiblioteca.correuOficial.trim(),
      });
      registreBibliotecaEnviat.value = true;
    } catch (error) {
      if (error.response?.status === 400 && error.response.data) {
        const errorsBackend = error.response.data;
        const errorsCamp = ["correu", "nom"]
          .map((camp) => errorsBackend[camp])
          .find((missatges) => Array.isArray(missatges));

        if (errorsCamp) {
          errorBiblioteca.value = errorsCamp.join(" ");
        } else {
          errorBiblioteca.value =
            "No s'ha pogut completar el registre. Revisa les dades i torna-ho a provar.";
        }
      } else {
        errorBiblioteca.value =
          "No s'ha pogut completar el registre. Torna-ho a provar més tard.";
      }
    } finally {
      enviant.value = false;
    }
    return;
  }

  if (tipusCompte.value === "repartidor") {
    if (!validaFormulariRepartidor()) {
      return;
    }

    await enviaRegistre(
      `${apiUrl}/api/auth/register/repartidor/`,
      dadesRegistreRepartidor(),
      campsApiRepartidor,
      errorsRepartidor,
    );
    return;
  }

  if (!validaFormulari()) {
    return;
  }

  await enviaRegistre(
    `${apiUrl}/api/auth/register/`,
    {
      nom: formulari.nom,
      correu: formulari.correu,
      adreca: formulari.adreca,
      num_carnet: formulari.numCarnet,
      contrasenya: formulari.contrasenya,
    },
    campsApiLector,
    errors,
  );
}
</script>

<template>
  <main
    class="register-page"
    :style="{ backgroundImage: `url(${bibliotecaImage})` }"
  >
    <div
      class="register-page__overlay"
      aria-hidden="true"
      @click.self="tornaInici"
    ></div>

    <section class="register-modal" aria-labelledby="register-title">
      <header class="register-modal__header">
        <div>
          <p class="register-modal__welcome">Benvingut/da a bookit.</p>
          <h1 id="register-title">Crear un compte</h1>
        </div>

        <button
          class="register-modal__close"
          type="button"
          aria-label="Tancar"
          @click="tornaInici"
        >
          ×
        </button>
      </header>

      <nav class="register-tabs" aria-label="Autenticació">
        <RouterLink class="register-tabs__tab" to="/inicia-sessio">
          Inicia Sessió
        </RouterLink>
        <button
          class="register-tabs__tab register-tabs__tab--active"
          type="button"
        >
          Registrar-se
        </button>
      </nav>

      <div v-if="registreBibliotecaEnviat" class="register-success" role="status">
        <h2>Revisa el teu correu</h2>
        <p>
          T'hem enviat un correu a
          <strong>{{ formulariBiblioteca.correuOficial }}</strong>
          amb l'enllaç per activar el compte de biblioteca.
        </p>
        <button
          class="register-form__submit"
          type="button"
          @click="tornaInici"
        >
          Tornar a l'inici
        </button>
      </div>

      <form
        v-else
        class="register-form"
        novalidate
        @submit.prevent="enviaFormulari"
      >
        <fieldset class="account-type">
          <legend>Com et vols registrar?</legend>

          <div class="account-type__options">
            <!-- 4. Botons del selector (substitueixen els 3 botons fixos) -->
            <button
              v-for="tipus in tipusComptes"
              :key="tipus.valor"
              class="account-type__option"
              :class="{
                'account-type__option--active': tipusCompte === tipus.valor,
              }"
              type="button"
              :aria-pressed="tipusCompte === tipus.valor"
              @click="seleccionaTipus(tipus.valor)"
            >
              <svg
                v-if="tipus.valor === 'lector'"
                aria-hidden="true"
                viewBox="0 0 24 24"
                focusable="false"
              >
                <circle cx="12" cy="7" r="3" />
                <path d="M6.5 20a5.5 5.5 0 0 1 11 0" />
              </svg>
              <svg
                v-else-if="tipus.valor === 'repartidor'"
                aria-hidden="true"
                viewBox="0 0 24 24"
                focusable="false"
              >
                <path d="M4 12h14" />
                <path d="m14 8 4 4-4 4" />
              </svg>
              <svg
                v-else
                aria-hidden="true"
                viewBox="0 0 24 24"
                focusable="false"
              >
                <rect x="5" y="6" width="14" height="12" rx="1.5" />
                <path d="M8 9h8M8 15h4" />
              </svg>
              {{ tipus.etiqueta }}
            </button>
          </div>

        </fieldset>

        <template v-if="tipusCompte === 'biblioteca'">
          <div class="register-form__field">
            <label for="correu-oficial">Correu electrònic oficial</label>
            <input
              id="correu-oficial"
              v-model="formulariBiblioteca.correuOficial"
              name="correu_oficial"
              type="email"
              autocomplete="email"
              placeholder="biblioteca@exemple.cat"
            />
          </div>

          <div class="register-form__field">
            <label for="nom-biblioteca">Nom de la biblioteca</label>
            <input
              id="nom-biblioteca"
              v-model="formulariBiblioteca.nom"
              name="nom_biblioteca"
              type="text"
              autocomplete="organization"
              placeholder="p. ex. Biblioteca Central"
            />
          </div>

          <div class="register-form__field">
            <label for="dni-nie-responsable">DNI / NIE del responsable</label>
            <input
              id="dni-nie-responsable"
              v-model="formulariBiblioteca.dniNie"
              name="dni_nie_responsable"
              type="text"
              autocomplete="off"
              placeholder="DNI / NIE"
            />
          </div>
          <p v-if="errorBiblioteca" class="register-form__general-error" role="alert">
            {{ errorBiblioteca }}
          </p>
        </template>

        <template v-else-if="tipusCompte === 'repartidor'">
          <div class="register-form__field">
            <label for="repartidor-correu">Correu electrònic</label>
            <input
              id="repartidor-correu"
              v-model="formulariRepartidor.correu"
              name="correu"
              type="email"
              autocomplete="email"
              placeholder="nom@exemple.cat"
              :aria-invalid="Boolean(errorsRepartidor.correu)"
              aria-describedby="repartidor-correu-error"
              @input="netejaErrorRepartidor('correu')"
            />
            <p
              id="repartidor-correu-error"
              class="register-form__error"
              aria-live="polite"
            >
              {{ errorsRepartidor.correu }}
            </p>
          </div>

          <div class="register-form__row">
            <div class="register-form__field">
              <label for="repartidor-nom">Nom</label>
              <input
                id="repartidor-nom"
                v-model="formulariRepartidor.nom"
                name="nom"
                type="text"
                autocomplete="given-name"
                placeholder="p. ex. Laia"
                :aria-invalid="Boolean(errorsRepartidor.nom)"
                aria-describedby="repartidor-nom-error"
                @input="netejaErrorRepartidor('nom')"
              />
              <p
                id="repartidor-nom-error"
                class="register-form__error"
                aria-live="polite"
              >
                {{ errorsRepartidor.nom }}
              </p>
            </div>

            <div class="register-form__field">
              <label for="repartidor-cognoms">Cognoms</label>
              <input
                id="repartidor-cognoms"
                v-model="formulariRepartidor.cognoms"
                name="cognoms"
                type="text"
                autocomplete="family-name"
                placeholder="p. ex. Vidal Serra"
                :aria-invalid="Boolean(errorsRepartidor.cognoms)"
                aria-describedby="repartidor-cognoms-error"
                @input="netejaErrorRepartidor('cognoms')"
              />
              <p
                id="repartidor-cognoms-error"
                class="register-form__error"
                aria-live="polite"
              >
                {{ errorsRepartidor.cognoms }}
              </p>
            </div>
          </div>

          <div class="register-form__row">
            <div class="register-form__field">
              <label for="repartidor-dni">DNI / NIE</label>
              <input
                id="repartidor-dni"
                v-model="formulariRepartidor.dni"
                name="dni"
                type="text"
                autocomplete="off"
                placeholder="00000000X"
                :aria-invalid="Boolean(errorsRepartidor.dni)"
                aria-describedby="repartidor-dni-error"
                @input="netejaErrorRepartidor('dni')"
              />
              <p
                id="repartidor-dni-error"
                class="register-form__error"
                aria-live="polite"
              >
                {{ errorsRepartidor.dni }}
              </p>
            </div>

            <div class="register-form__field">
              <label for="repartidor-telefon">Telèfon</label>
              <input
                id="repartidor-telefon"
                v-model="formulariRepartidor.telefon"
                name="telefon"
                type="tel"
                autocomplete="tel"
                placeholder="+34 600 000 000"
                :aria-invalid="Boolean(errorsRepartidor.telefon)"
                aria-describedby="repartidor-telefon-error"
                @input="netejaErrorRepartidor('telefon')"
              />
              <p
                id="repartidor-telefon-error"
                class="register-form__error"
                aria-live="polite"
              >
                {{ errorsRepartidor.telefon }}
              </p>
            </div>
          </div>

          <div class="register-form__field">
            <label for="repartidor-vehicle">Tipus de vehicle</label>
            <select
              id="repartidor-vehicle"
              v-model="formulariRepartidor.vehicle"
              name="vehicle"
              :aria-invalid="Boolean(errorsRepartidor.vehicle)"
              aria-describedby="repartidor-vehicle-error"
              @change="netejaErrorRepartidor('vehicle')"
            >
              <option value="" disabled>Selecciona una opció</option>
              <option
                v-for="vehicle in tipusVehicles"
                :key="vehicle.valor"
                :value="vehicle.valor"
              >
                {{ vehicle.etiqueta }}
              </option>
            </select>
            <p
              id="repartidor-vehicle-error"
              class="register-form__error"
              aria-live="polite"
            >
              {{ errorsRepartidor.vehicle }}
            </p>
          </div>

          <div class="register-form__row">
            <div v-if="demanaMatricula" class="register-form__field">
              <label for="repartidor-matricula">Matrícula</label>
              <input
                id="repartidor-matricula"
                v-model="formulariRepartidor.matricula"
                name="matricula"
                type="text"
                autocomplete="off"
                placeholder="0000 XXX"
                :aria-invalid="Boolean(errorsRepartidor.matricula)"
                aria-describedby="repartidor-matricula-error"
                @input="netejaErrorRepartidor('matricula')"
              />
              <p
                id="repartidor-matricula-error"
                class="register-form__error"
                aria-live="polite"
              >
                {{ errorsRepartidor.matricula }}
              </p>
            </div>

            <div
              class="register-form__field"
              :class="{ 'register-form__field--wide': !demanaMatricula }"
            >
              <label for="repartidor-seguretat-social">
                Número de la Seguretat Social
              </label>
              <input
                id="repartidor-seguretat-social"
                v-model="formulariRepartidor.numSeguretatSocial"
                name="num_seguretat_social"
                type="text"
                inputmode="numeric"
                autocomplete="off"
                placeholder="00/00000000/00"
                :aria-invalid="Boolean(errorsRepartidor.numSeguretatSocial)"
                aria-describedby="repartidor-seguretat-social-error"
                @input="netejaErrorRepartidor('numSeguretatSocial')"
              />
              <p
                id="repartidor-seguretat-social-error"
                class="register-form__error"
                aria-live="polite"
              >
                {{ errorsRepartidor.numSeguretatSocial }}
              </p>
            </div>
          </div>

          <div class="register-form__field">
            <label for="repartidor-contrasenya">Contrasenya</label>
            <input
              id="repartidor-contrasenya"
              v-model="formulariRepartidor.contrasenya"
              name="contrasenya"
              type="password"
              autocomplete="new-password"
              placeholder="Mínim 8 caràcters"
              :aria-invalid="Boolean(errorsRepartidor.contrasenya)"
              aria-describedby="repartidor-contrasenya-error"
              @input="netejaErrorRepartidor('contrasenya')"
            />
            <p
              id="repartidor-contrasenya-error"
              class="register-form__error"
              aria-live="polite"
            >
              {{ errorsRepartidor.contrasenya }}
            </p>
          </div>

          <div class="register-form__field">
            <label for="repartidor-confirmar-contrasenya">
              Confirmar contrasenya
            </label>
            <input
              id="repartidor-confirmar-contrasenya"
              v-model="formulariRepartidor.confirmarContrasenya"
              name="confirmar_contrasenya"
              type="password"
              autocomplete="new-password"
              placeholder="Repeteix la contrasenya"
              :aria-invalid="Boolean(errorsRepartidor.confirmarContrasenya)"
              aria-describedby="repartidor-confirmar-contrasenya-error"
              @input="netejaErrorRepartidor('confirmarContrasenya')"
            />
            <p
              id="repartidor-confirmar-contrasenya-error"
              class="register-form__error"
              aria-live="polite"
            >
              {{ errorsRepartidor.confirmarContrasenya }}
            </p>
          </div>
        </template>

        <template v-else>
          <div class="register-form__field">
            <label for="correu">Correu electrònic</label>
            <input
              id="correu"
              v-model="formulari.correu"
              name="correu"
              type="email"
              autocomplete="email"
              placeholder="nom@exemple.cat"
              :aria-invalid="Boolean(errors.correu)"
              aria-describedby="correu-error"
              @input="netejaError('correu')"
            />
            <p id="correu-error" class="register-form__error" aria-live="polite">
              {{ errors.correu }}
            </p>
          </div>

          <div class="register-form__field">
            <label for="nom">Nom complet</label>
            <input
              id="nom"
              v-model="formulari.nom"
              name="nom"
              type="text"
              autocomplete="name"
              placeholder="p. ex. Laia Vidal Serra"
              :aria-invalid="Boolean(errors.nom)"
              aria-describedby="nom-error"
              @input="netejaError('nom')"
            />
            <p id="nom-error" class="register-form__error" aria-live="polite">
              {{ errors.nom }}
            </p>
          </div>

          <div class="register-form__field">
            <label for="adreca">Adreça física</label>
            <input
              id="adreca"
              v-model="formulari.adreca"
              name="adreca"
              type="text"
              autocomplete="street-address"
              placeholder="Carrer, número, pis i porta"
              :aria-invalid="Boolean(errors.adreca)"
              aria-describedby="adreca-error"
              @input="netejaError('adreca')"
            />
            <p id="adreca-error" class="register-form__error" aria-live="polite">
              {{ errors.adreca }}
            </p>
          </div>

          <div class="register-form__field">
            <label for="num-carnet">Número de carnet de biblioteca</label>
            <input
              id="num-carnet"
              v-model="formulari.numCarnet"
              name="num_carnet"
              type="text"
              inputmode="numeric"
              autocomplete="off"
              placeholder="0000000000"
              :aria-invalid="Boolean(errors.numCarnet)"
              aria-describedby="num-carnet-help num-carnet-error"
              @input="netejaError('numCarnet')"
            />
            <p
              id="num-carnet-error"
              class="register-form__error"
              aria-live="polite"
            >
              {{ errors.numCarnet }}
            </p>
          </div>

          <div class="register-form__field">
            <label for="contrasenya">Contrasenya</label>
            <input
              id="contrasenya"
              v-model="formulari.contrasenya"
              name="contrasenya"
              type="password"
              autocomplete="new-password"
              placeholder="Mínim 8 caràcters"
              :aria-invalid="Boolean(errors.contrasenya)"
              aria-describedby="contrasenya-error"
              @input="netejaError('contrasenya')"
            />
            <p
              id="contrasenya-error"
              class="register-form__error"
              aria-live="polite"
            >
              {{ errors.contrasenya }}
            </p>
          </div>

          <div class="register-form__field">
            <label for="confirmar-contrasenya">Confirmar contrasenya</label>
            <input
              id="confirmar-contrasenya"
              v-model="formulari.confirmarContrasenya"
              name="confirmar_contrasenya"
              type="password"
              autocomplete="new-password"
              placeholder="Repeteix la contrasenya"
              :aria-invalid="Boolean(errors.confirmarContrasenya)"
              aria-describedby="confirmar-contrasenya-error"
              @input="netejaError('confirmarContrasenya')"
            />
            <p
              id="confirmar-contrasenya-error"
              class="register-form__error"
              aria-live="polite"
            >
              {{ errors.confirmarContrasenya }}
            </p>
          </div>
        </template>

        <label class="register-form__terms" for="accepta-termes">
          <input id="accepta-termes" name="accepta_termes" type="checkbox" />
          <span>
            Accepto els
            <a href="#" @click.prevent>termes d'ús</a>
            i la
            <a href="#" @click.prevent>política de privacitat</a>.
          </span>
        </label>

        <p
          v-if="errorGeneral"
          class="register-form__general-error"
          role="alert"
        >
          {{ errorGeneral }}
        </p>

        <button
          class="register-form__submit"
          type="submit"
          :disabled="enviant"
          :aria-busy="enviant"
        >
          {{ enviant ? "Registrant..." : "Completar Registre" }}
          <span aria-hidden="true">→</span>
        </button>
      </form>
    </section>
  </main>
</template>

<style scoped>
.register-page {
  position: relative;
  display: flex;
  min-height: 100svh;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  box-sizing: border-box;
  background-position: center;
  background-size: cover;
  overflow: hidden;
}

.register-page__overlay {
  position: fixed;
  inset: 0;
  background: rgb(25 26 31 / 58%);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
}

.register-modal {
  position: relative;
  z-index: 1;
  width: min(100%, 360px);
  max-height: calc(100svh - 2rem);
  box-sizing: border-box;
  overflow-y: auto;
  padding: 0.8rem 1.25rem;
  border-radius: 0.7rem;
  color: #4d4541;
  background: #fffdf8;
  box-shadow: 0 1.2rem 3rem rgb(0 0 0 / 30%);
}

.register-modal__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 0.5rem;
}

.register-modal__welcome {
  margin: 0 0 0.25rem;
  color: #756d66;
  font-size: 0.58rem;
  font-weight: 700;
}

.register-modal h1 {
  margin: 0;
  color: #442d2a;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.35rem;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.1;
}

.register-modal__close {
  display: grid;
  width: 1.7rem;
  height: 1.7rem;
  flex: 0 0 1.7rem;
  place-items: center;
  padding: 0;
  border: 1px solid #e5dcd0;
  border-radius: 0.45rem;
  color: #8d8177;
  background: transparent;
  cursor: pointer;
  font-size: 1.35rem;
  font-weight: 300;
  line-height: 1;
}

.register-modal__close:hover,
.register-modal__close:focus-visible {
  color: #870000;
  border-color: #870000;
}

.register-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.2rem;
  margin-bottom: 0.55rem;
  padding: 0.2rem;
  border-radius: 0.45rem;
  background: #f3ecdf;
}

.register-tabs__tab {
  display: grid;
  place-items: center;
  min-height: 2.1rem;
  padding: 0.45rem 0.35rem;
  border: 0;
  border-radius: 0.35rem;
  color: #837a72;
  background: transparent;
  cursor: pointer;
  font: inherit;
  font-size: 0.7rem;
  font-weight: 700;
  text-decoration: none;
}

.register-tabs__tab--active {
  color: #a00000;
  background: #fffdf8;
  box-shadow: 0 1px 4px rgb(91 47 22 / 14%);
}

.register-form {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.account-type {
  margin: 0 0 0.15rem;
  padding: 0;
  border: 0;
}

.account-type legend {
  margin-bottom: 0.4rem;
  color: #4d4541;
  font-size: 0.62rem;
  font-weight: 700;
}

.account-type__options {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.35rem;
}

.account-type__option {
  display: flex;
  min-height: 1.65rem;
  align-items: center;
  justify-content: center;
  gap: 0.25rem;
  padding: 0.25rem 0.2rem;
  border: 1px solid #e4d9cd;
  border-radius: 0.4rem;
  color: #6f6862;
  background: transparent;
  cursor: pointer;
  font: inherit;
  font-size: 0.58rem;
  font-weight: 700;
}

.account-type__option svg {
  width: 0.85rem;
  height: 0.85rem;
  fill: none;
  stroke: currentColor;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 1.7;
  flex: 0 0 0.85rem;
}

.account-type__option--active {
  border: 2px solid #a00000;
  color: #850000;
  background: #f8edda;
}

.register-form__field {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}

.register-form__field label {
  color: #4d4541;
  font-size: 0.62rem;
  font-weight: 700;
}

.register-form__row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem;
}

.register-form__field--wide {
  grid-column: 1 / -1;
}

.register-form__field input,
.register-form__field select {
  box-sizing: border-box;
  width: 100%;
  min-height: 0.5 rem;
  padding: 0.1rem 0.55rem;
  border: 1px solid #e1d8cd;
  border-radius: 0.35rem;
  color: #4d4541;
  background: #fff;
  font: inherit;
  font-size: 0.63rem;
}

.register-form__field input::placeholder {
  color: #aea7a0;
}

.register-form__field select {
  min-height: 1.6rem;
  cursor: pointer;
}

.register-form__field input:focus,
.register-form__field select:focus {
  outline: 2px solid #a00000;
  outline-offset: 1px;
}

.register-form__help {
  margin: 0;
  color: #989089;
  font-size: 0.5rem;
}

.register-form__error {
  min-height: 0;
  margin: 0;
  color: #a00000;
  font-size: 0.55rem;
}

.register-form__terms {
  display: flex;
  align-items: flex-start;
  gap: 0.35rem;
  margin-top: 0.05rem;
  color: #827a73;
  font-size: 0.55rem;
  line-height: 1.35;
}

.register-form__terms input {
  width: 0.75rem;
  height: 0.75rem;
  flex: 0 0 auto;
  margin: 0.05rem 0 0;
  accent-color: #a00000;
}

.register-form__terms a {
  color: inherit;
  text-decoration: underline;
}

.register-form__submit {
  display: flex;
  min-height: 1.8rem;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  margin-top: 0.05rem;
  padding: 0.3rem 1rem;
  border: 0;
  border-radius: 0.35rem;
  color: #fff;
  background: #a00000;
  box-shadow: 0 0.2rem 0.35rem rgb(91 0 0 / 20%);
  cursor: pointer;
  font: inherit;
  font-size: 0.7rem;
  font-weight: 700;
}

.register-form__submit:hover,
.register-form__submit:focus-visible {
  background: #850000;
}

.register-form__submit:focus-visible,
.account-type__option:focus-visible,
.register-tabs__tab:focus-visible {
  outline: 2px solid #a00000;
  outline-offset: 2px;
}

.register-form__submit span {
  font-size: 1rem;
  font-weight: 400;
}

.register-form__general-error {
  margin: 0;
  color: #a00000;
  font-size: 0.55rem;
  line-height: 1.2;
  text-align: center;
}

.register-success {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
  color: #4d4541;
  font-size: 0.7rem;
  line-height: 1.4;
  text-align: center;
}

.register-success h2 {
  margin: 0;
  color: #442d2a;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.15rem;
}

.register-success p {
  margin: 0;
}

.register-form__submit:disabled {
  cursor: wait;
  opacity: 0.7;
}

@media (max-width: 420px) {
  .register-page {
    align-items: flex-start;
    padding: 0.6rem;
  }

  .register-modal {
    max-height: calc(100svh - 1.2rem);
    padding: 0.8rem 1.1rem;
  }

  .account-type__option {
    font-size: 0.52rem;
  }
}
</style>
