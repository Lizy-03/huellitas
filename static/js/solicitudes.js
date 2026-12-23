document.addEventListener("DOMContentLoaded", () => {

    const dialogo = document.getElementById(
        "dialogo-solicitud"
    );

    if (!dialogo) return;

    const formulario = document.getElementById(
        "form-gestion-solicitud"
    );

    const accion = document.getElementById(
        "accion-solicitud"
    );

    const titulo = document.getElementById(
        "titulo-dialogo-solicitud"
    );

    const descripcion = document.getElementById(
        "descripcion-dialogo-solicitud"
    );

    const grupoMotivo = document.getElementById(
        "grupo-motivo-solicitud"
    );

    const motivo = document.getElementById(
        "motivo-solicitud"
    );

    const confirmar = document.getElementById(
        "confirmar-accion-solicitud"
    );

    const configuraciones = {

        aprobar: {
            titulo: "Aprobar solicitud",
            descripcion:
                "La mascota pasará a estar en proceso de adopción " +
                "y dejará de recibir nuevas solicitudes.",
            boton: "Aprobar solicitud"
        },

        rechazar: {
            titulo: "Rechazar solicitud",
            descripcion:
                "El solicitante podrá consultar el motivo de tu decisión.",
            boton: "Rechazar solicitud"
        },

        cancelar: {
            titulo: "Confirmar cancelación",
            descripcion:
                "La solicitud será cancelada. Si la adopción estaba " +
                "en proceso, la mascota volverá a estar disponible.",
            boton: "Confirmar cancelación"
        },

        completar: {
            titulo: "Confirmar adopción",
            descripcion:
                "Confirma únicamente si la mascota ya fue entregada. " +
                "Las demás solicitudes pendientes se cerrarán.",
            boton: "Confirmar adopción"
        }

    };

    document.querySelectorAll(
        "[data-accion-solicitud]"
    ).forEach(boton => {

        boton.addEventListener("click", () => {

            const tipo = boton.dataset.accionSolicitud;

            const configuracion = configuraciones[tipo];

            if (!configuracion) return;

            formulario.reset();

            accion.value = tipo;

            titulo.textContent = configuracion.titulo;

            descripcion.textContent =
                configuracion.descripcion;

            confirmar.textContent =
                configuracion.boton;

            const requiereMotivo = tipo === "rechazar";

            grupoMotivo.hidden = !requiereMotivo;

            motivo.disabled = !requiereMotivo;

            motivo.required = requiereMotivo;

            dialogo.showModal();

            if (requiereMotivo) {
                motivo.focus();
            }

        });

    });

    document.getElementById(
        "cerrar-dialogo-solicitud"
    ).addEventListener("click", () => {

        dialogo.close();

    });

});

// Filtrado automático de solicitudes.

document.addEventListener("DOMContentLoaded", () => {

    const formulario = document.getElementById(
        "form-filtro-solicitudes"
    );

    if (!formulario) return;

    const selector = formulario.querySelector(
        'select[name="estado"]'
    );

    if (!selector) return;

    selector.addEventListener("change", () => {

        formulario.requestSubmit();

    });

});
