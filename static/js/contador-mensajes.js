document.addEventListener("DOMContentLoaded", () => {

    const contadores = document.querySelectorAll(
        "[data-contador-mensajes]"
    );

    if (!contadores.length) return;

    const url = contadores[0].dataset.url;

    let consultando = false;

    function mostrarCantidad(cantidad) {

        if (
            !Number.isInteger(cantidad) ||
            cantidad < 0
        ) {
            return;
        }

        contadores.forEach(contador => {

            contador.dataset.cantidad = cantidad;

            contador.textContent =
                cantidad > 99
                    ? "99+"
                    : cantidad;

            contador.hidden = cantidad === 0;

            const enlace = contador.closest("a");

            if (enlace) {

                enlace.setAttribute(
                    "aria-label",
                    cantidad > 0
                        ? `Mensajes, ${cantidad} sin leer`
                        : "Mensajes"
                );

            }

        });
    }

    async function consultarMensajes() {

        if (document.hidden || consultando) {
            return;
        }

        const panel = document.querySelector(
            ".distribucion-mensajeria"
        );

        const historial = document.getElementById(
            "historial-chat"
        );

        if (
            panel &&
            (
                !historial ||
                historial.dataset.pagina === "1"
            )
        ) {
            return;
        }

        consultando = true;

        try {

            const respuesta = await fetch(url, {

                method: "GET",

                credentials: "same-origin",

                cache: "no-store",

                headers: {
                    "X-Requested-With": "XMLHttpRequest"
                }

            });

            if (!respuesta.ok) return;

            const datos = await respuesta.json();

            mostrarCantidad(datos.cantidad);

        } catch (error) {

            // Mantener el contador anterior
            // si existe un problema de conexión.

        } finally {

            consultando = false;

        }
    }

    window.addEventListener(
        "contador-mensajes-actualizado",
        evento => {

            mostrarCantidad(evento.detail);

        }
    );

    document.addEventListener(
        "visibilitychange",
        () => {

            if (!document.hidden) {

                consultarMensajes();

            }

        }
    );

    setInterval(consultarMensajes, 10000);

    consultarMensajes();

});
