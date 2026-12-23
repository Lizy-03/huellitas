(() => {

    const raiz = document.documentElement;

    const autenticado = Boolean(
        raiz.dataset.temaCuenta
    );

    let temaActual = raiz.dataset.temaCuenta || "claro";

    // Los visitantes conservan el tema en su navegador.

    if (!autenticado) {

        try {

            temaActual =
                localStorage.getItem("huellitas-tema") ||
                "claro";

        } catch (error) {
            temaActual = "claro";
        }
    }

    if (temaActual !== "oscuro") {
        temaActual = "claro";
    }

    function aplicarTema(tema) {

        temaActual = tema;

        const oscuro = tema === "oscuro";

        raiz.setAttribute(
            "data-bs-theme",
            oscuro ? "dark" : "light"
        );

        const icono = document.getElementById("icono-tema");
        const boton = document.getElementById("cambiar-tema");

        
if (icono) {

    icono.innerHTML = oscuro
        ? `
            <svg width="22" height="22"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true">

                <circle cx="12" cy="12" r="4"/>
                <path d="M12 2v2
                        M12 20v2
                        M2 12h2
                        M20 12h2
                        M4.93 4.93l1.42 1.42
                        M17.65 17.65l1.42 1.42
                        M4.93 19.07l1.42-1.42
                        M17.65 6.35l1.42-1.42"/>

            </svg>
        `
        : `
            <svg width="22" height="22"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true">

                <path d="M20.9 13.35A9 9 0 1 1
                        10.65 3.1
                        A7 7 0 0 0 20.9 13.35Z"/>

            </svg>
        `;
}


        if (boton) {

            boton.setAttribute(
                "aria-label",
                oscuro
                    ? "Activar modo claro"
                    : "Activar modo oscuro"
            );

            boton.setAttribute(
                "aria-pressed",
                String(oscuro)
            );
        }

        if (!autenticado) {

            try {

                localStorage.setItem(
                    "huellitas-tema",
                    tema
                );

            } catch (error) {
                // El tema funciona durante la visita.
            }
        }
    }

    aplicarTema(temaActual);

    document.addEventListener("DOMContentLoaded", () => {

        aplicarTema(temaActual);

        const boton = document.getElementById("cambiar-tema");

        const formulario = document.getElementById(
            "form-tema-cuenta"
        );

        if (!boton) return;

        boton.addEventListener("click", async () => {

            const nuevoTema =
                temaActual === "oscuro"
                    ? "claro"
                    : "oscuro";

            if (!autenticado) {

                aplicarTema(nuevoTema);

                return;
            }

            if (!formulario) return;

            boton.disabled = true;

            const datos = new FormData(formulario);

            datos.set("tema", nuevoTema);

            try {

                const respuesta = await fetch(
                    formulario.action,
                    {
                        method: "POST",
                        body: datos,
                        credentials: "same-origin",
                        headers: {
                            "Accept": "application/json"
                        }
                    }
                );

                if (!respuesta.ok || respuesta.redirected) {

                    throw new Error(
                        "No se pudo guardar el tema."
                    );
                }

                const resultado = await respuesta.json();

                if (!resultado.correcto) {

                    throw new Error(
                        "No se pudo guardar el tema."
                    );
                }

                aplicarTema(resultado.tema);

                raiz.dataset.temaCuenta = resultado.tema;

                document.querySelectorAll(
                    '.opciones-tema input[name="tema"]'
                ).forEach(campo => {

                    campo.checked =
                        campo.value === resultado.tema;
                });

            } catch (error) {

                alert(
                    "No se pudo guardar tu preferencia. " +
                    "Inténtalo nuevamente."
                );

            } finally {

                boton.disabled = false;
            }
        });
    });
})();
