import { createApp, nextTick } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import axios from "axios";
import ResetPasswordView from "../views/ResetPasswordView.vue";

vi.mock("axios", () => ({
  default: {
    post: vi.fn(),
  },
}));

const URL_API =
  "http://localhost:8000/api/auth/contrasenya/restablir/uid%2F1/token%2B1/";

let app;

async function renderitza(ruta = "/canviar-contrasenya/uid%2F1/token%2B1") {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "home", component: { template: "<p>Inici</p>" } },
      {
        path: "/inicia-sessio",
        name: "inici-sessio",
        component: { template: "<p>Login</p>" },
      },
      {
        path: "/canviar-contrasenya/:uidb64?/:token?",
        name: "restablir-contrasenya",
        component: ResetPasswordView,
      },
    ],
  });
  await router.push(ruta);
  await router.isReady();

  const element = document.createElement("div");
  document.body.appendChild(element);
  app = createApp(ResetPasswordView);
  app.use(router);
  app.mount(element);
  await nextTick();
  return element;
}

function escriu(element, id, valor) {
  const input = element.querySelector(`#${id}`);
  input.value = valor;
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

async function envia(element, contrasenya, confirmacio = contrasenya) {
  escriu(element, "nova-contrasenya", contrasenya);
  escriu(element, "confirmar-nova-contrasenya", confirmacio);
  element.querySelector("form").dispatchEvent(new Event("submit"));
  await nextTick();
  await new Promise((resolve) => setTimeout(resolve));
  await nextTick();
}

afterEach(() => {
  app?.unmount();
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

describe("pàgina de restabliment de contrasenya", () => {
  it("envia la contrasenya nova i mostra la confirmació", async () => {
    axios.post.mockResolvedValue({
      data: { detail: "La contrasenya s'ha canviat correctament." },
    });
    const element = await renderitza();

    await envia(element, "Nova-Contrasenya-82!");

    expect(axios.post).toHaveBeenCalledWith(URL_API, {
      contrasenya: "Nova-Contrasenya-82!",
    });
    expect(element.textContent).toContain(
      "La contrasenya s'ha canviat correctament.",
    );
  });

  it("mostra els camps obligatoris i no envia res", async () => {
    const element = await renderitza();

    await envia(element, "", "");

    expect(element.querySelector("#nova-contrasenya-error").textContent).toBe(
      "Aquest camp és obligatori.",
    );
    expect(
      element.querySelector("#confirmar-nova-contrasenya-error").textContent,
    ).toBe("Aquest camp és obligatori.");
    expect(axios.post).not.toHaveBeenCalled();
  });

  it("no envia res si les contrasenyes no coincideixen", async () => {
    const element = await renderitza();

    await envia(element, "Nova-Contrasenya-82!", "Una-altra-contrasenya");

    expect(
      element.querySelector("#confirmar-nova-contrasenya-error").textContent,
    ).toBe("Les contrasenyes no coincideixen.");
    expect(axios.post).not.toHaveBeenCalled();
  });

  it("mostra els errors de validació retornats pel backend", async () => {
    axios.post.mockRejectedValue({
      response: {
        status: 400,
        data: {
          contrasenya: [
            "Aquesta contrasenya és massa curta. Ha de tenir com a mínim 8 caràcters.",
          ],
        },
      },
    });
    const element = await renderitza();

    await envia(element, "curta");

    expect(element.querySelector("#nova-contrasenya-error").textContent).toContain(
      "massa curta",
    );
  });

  it("mostra l'error quan l'enllaç ha caducat o ja s'ha utilitzat", async () => {
    axios.post.mockRejectedValue({
      response: {
        status: 400,
        data: {
          detail:
            "L'enllaç per canviar la contrasenya no és vàlid o ha caducat.",
        },
      },
    });
    const element = await renderitza();

    await envia(element, "Nova-Contrasenya-82!");

    expect(element.querySelector(".reset-password-form__general-error").textContent)
      .toContain("no és vàlid o ha caducat");
  });
});
