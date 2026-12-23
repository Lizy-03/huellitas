document.addEventListener("DOMContentLoaded", () => {

    const contadores = document.querySelectorAll("[data-contador-solicitudes]");

    if (!contadores.length) return;

    let consultando = false;

    function mostrarCantidad(cantidad) {

        if (!Number.isInteger(cantidad) || cantidad < 0) return;

        contadores.forEach(contador => {

            contador.dataset.cantidad = cantidad;
            contador.textContent = cantidad > 99 ? "99+" : cantidad;
            contador.hidden = cantidad === 0;
            contador.setAttribute("aria-label", `${cantidad} solicitudes pendientes`);

            const enlace = contador.closest("a");

            if (enlace) {
                const etiqueta = contador.dataset.etiqueta || "Solicitudes";
                enlace.setAttribute("aria-label",
                    cantidad ? `${etiqueta}, ${cantidad} pendientes` : etiqueta
                );
            }

        });

    }

    async function consultar() {

        if (document.hidden || consultando) return;

        consultando = true;

        try {

            const respuesta = await fetch(contadores[0].dataset.url, {
                method: "GET",
                credentials: "same-origin",
                cache: "no-store"
            });

            if (!respuesta.ok) return;

            const datos = await respuesta.json();
            mostrarCantidad(datos.cantidad);

        } catch (error) {

            // Conservar el último contador durante una desconexión.

        } finally {

            consultando = false;

        }

    }

    mostrarCantidad(Number(contadores[0].dataset.cantidad));
    document.addEventListener("visibilitychange", consultar);
    window.setInterval(consultar, 10000);

});
