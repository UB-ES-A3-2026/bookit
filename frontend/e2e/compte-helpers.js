export const CONTRASENYA_PROVA = "Llibres-de-tardor-24";

export const PERFIL_PROVA = {
  id: 25,
  nom: "Laia Vidal",
  correu: "laia.e2e@example.com",
  rol: "usuari",
  adreca: "C/ Major 1",
  num_carnet: "1234567890",
};

export async function iniciarSessio(page, { rol = "usuari", comanda = [] } = {}) {
  const usuari = {
    ...PERFIL_PROVA,
    rol,
  };

  await page.addInitScript(({ usuariInicial, comandaInicial }) => {
    if (!sessionStorage.getItem("bookit.sessio")) {
      sessionStorage.setItem(
        "bookit.sessio",
        JSON.stringify({
          accessToken: "token-e2e-compte",
          refreshToken: "refresh-e2e-compte",
          usuari: usuariInicial,
          rol: usuariInicial.rol,
        }),
      );
    }

    if (comandaInicial.length) {
      localStorage.setItem(`bookit.comanda.${usuariInicial.id}`, JSON.stringify(comandaInicial));
    }
  }, { usuariInicial: usuari, comandaInicial: comanda });
}

export async function simularApiCompte(page, opcions = {}) {
  const estat = {
    perfil: { ...PERFIL_PROVA },
    contrasenya: CONTRASENYA_PROVA,
    canvisPerfil: [],
    canvisContrasenya: [],
    esborrats: [],
    inicisSessio: [],
  };

  await page.route("**/api/**", async (route) => {
    const peticio = route.request();
    const ruta = new URL(peticio.url()).pathname;
    const metode = peticio.method();

    if (ruta === "/api/prestecs/notificacions/" && metode === "GET") {
      await route.fulfill({ status: 200, json: [] });
      return;
    }

    if (ruta === "/api/auth/me/" && metode === "GET") {
      await route.fulfill({ status: 200, json: estat.perfil });
      return;
    }

    if (ruta === "/api/auth/me/" && metode === "PATCH") {
      const canvis = peticio.postDataJSON();
      estat.canvisPerfil.push(canvis);
      const resposta = await opcions.editaPerfil?.(canvis, estat);
      if (resposta) {
        await respon(route, resposta);
        return;
      }

      estat.perfil = { ...estat.perfil, ...canvis };
      await route.fulfill({ status: 200, json: estat.perfil });
      return;
    }

    if (ruta === "/api/auth/contrasenya/" && metode === "POST") {
      const dades = peticio.postDataJSON();
      estat.canvisContrasenya.push(dades);
      const resposta = await opcions.canviaContrasenya?.(dades, estat) ?? {
        status: 200,
        body: { detail: "Has canviat la contrasenya." },
      };
      if (resposta.status === 200) {
        estat.contrasenya = dades.contrasenya_nova;
      }
      await respon(route, resposta);
      return;
    }

    if (ruta === "/api/auth/me/esborrar/" && metode === "POST") {
      const dades = peticio.postDataJSON();
      estat.esborrats.push(dades);
      const resposta = await opcions.esborraCompte?.(dades, estat) ?? {
        status: 204,
      };
      await respon(route, resposta);
      return;
    }

    if (ruta === "/api/auth/login/" && metode === "POST") {
      const dades = peticio.postDataJSON();
      estat.inicisSessio.push(dades);
      if (dades.correu === estat.perfil.correu && dades.contrasenya === estat.contrasenya) {
        await route.fulfill({
          status: 200,
          json: { access: "token-e2e-nou", refresh: "refresh-e2e-nou" },
        });
      } else {
        await route.fulfill({
          status: 401,
          json: { detail: "El correu o la contrasenya no són correctes." },
        });
      }
      return;
    }

    await route.fulfill({
      status: 404,
      json: { detail: `Endpoint E2E no preparat: ${metode} ${ruta}` },
    });
  });

  return estat;
}

export async function obrirPerfilDesDelMenu(page, etiqueta = "El meu perfil") {
  await page.goto("/");
  await page.getByRole("button", { name: /Laia Vidal/ }).click();
  await page.getByRole("link", { name: etiqueta, exact: true }).click();
  await page.getByRole("heading", { name: "El meu perfil", exact: true }).waitFor();
}

async function respon(route, resposta) {
  if (resposta.status === 204) {
    await route.fulfill({ status: 204, body: "" });
    return;
  }
  await route.fulfill({
    status: resposta.status,
    contentType: "application/json",
    body: JSON.stringify(resposta.body ?? {}),
  });
}
