document.addEventListener("DOMContentLoaded", () => {

    const form = document.getElementById(
        "form-publicacion"
    );

    if (!form) return;

    const categorias = form.querySelectorAll(
        '[name="categoria"]'
    );

    function mostrarCampos() {

        const categoria = form.querySelector(
            '[name="categoria"]:checked'
        )?.value;

        form.querySelectorAll("[data-grupo]").forEach(grupo => {

            const visible = grupo.dataset.grupo === "salud"
                ? categoria === "adopcion"
                : categoria === "perdida" ||
                    categoria === "encontrada";

            grupo.hidden = !visible;

            grupo.querySelectorAll(
                "input, select, textarea"
            ).forEach(campo => {

                campo.disabled = !visible;

            });

        });

        const campoFecha = form.querySelector(
            '[name="fecha_evento"]'
        );

        if (campoFecha) {

            campoFecha.required =
                categoria === "perdida" ||
                categoria === "encontrada";

            campoFecha.setCustomValidity("");

        }

        const etiquetaFecha = form.querySelector(
            'label[for="id_fecha_evento"]'
        );

        if (etiquetaFecha) {

            etiquetaFecha.textContent =
                categoria === "perdida"
                    ? "Fecha de pérdida:"
                    : "Fecha de hallazgo:";

        }

    }

    categorias.forEach(categoria => {

        categoria.addEventListener(
            "change",
            mostrarCampos
        );

    });

mostrarCampos();

// Validar la fecha antes de enviar el formulario.

const fechaEvento = form.querySelector(
    '[name="fecha_evento"]'
);

function validarFecha() {

    const categoria = form.querySelector(
        '[name="categoria"]:checked'
    )?.value;

    if (
        categoria !== "perdida" &&
        categoria !== "encontrada"
    ) {

        return true;

    }

    fechaEvento.disabled = false;
    fechaEvento.required = true;

    fechaEvento.setCustomValidity("");

    if (!fechaEvento.value) {

        fechaEvento.setCustomValidity(
            "Indica la fecha de pérdida o hallazgo."
        );

    } else if (
        fechaEvento.max &&
        fechaEvento.value > fechaEvento.max
    ) {

        fechaEvento.setCustomValidity(
            "La fecha no puede ser futura."
        );

    }

    return fechaEvento.reportValidity();

}

if (fechaEvento) {

    fechaEvento.addEventListener("input", () => {

        fechaEvento.setCustomValidity("");

    });

    fechaEvento.addEventListener("change", () => {

        fechaEvento.setCustomValidity("");

    });

    form.addEventListener("click", evento => {

        const boton = evento.target.closest(
            'button[type="submit"]'
        );

        if (!boton) return;

        if (!validarFecha()) {

            evento.preventDefault();
            evento.stopImmediatePropagation();

        }

    }, true);

    form.addEventListener("submit", evento => {

        if (!validarFecha()) {

            evento.preventDefault();
            evento.stopImmediatePropagation();

        }

    }, true);

}

const principal = document.getElementById(
    "id_foto_principal"
);

    const ranuras = [];

    function actualizarPrincipal() {

        if (!principal) return;

        const disponibles = ranuras
            .filter(ranura => ranura.ocupada())
            .map(ranura => ranura.numero);

        Array.from(principal.options).forEach(opcion => {

            opcion.disabled =
                disponibles.length > 0 &&
                !disponibles.includes(opcion.value);

        });

        if (
            disponibles.length > 0 &&
            !disponibles.includes(principal.value)
        ) {

            principal.value = disponibles[0];

        }

        if (disponibles.length === 0) {

            principal.value = "1";

        }

    }

    form.querySelectorAll(
        ".contenedor-foto"
    ).forEach(contenedor => {

        const archivo = contenedor.querySelector(
            'input[type="file"]'
        );

        const imagen = contenedor.querySelector(
            ".foto-preview"
        );

        const texto = contenedor.querySelector(
            ".texto-foto"
        );

        const quitar = contenedor.querySelector(
            ".quitar-foto-publicacion"
        );

        const restaurar = contenedor.querySelector(
            ".restaurar-foto-publicacion"
        );

        const campoQuitar = contenedor.querySelector(
            'input[type="hidden"][name^="quitar"]'
        );

        const original = (
            contenedor.dataset.fotoActual || ""
        );

        const numero = archivo.name.replace("foto", "");

        let urlTemporal = null;

        function fueRetirada() {

            return campoQuitar?.value === "1";

        }

        function eliminarTemporal() {

            if (urlTemporal) {

                URL.revokeObjectURL(urlTemporal);

                urlTemporal = null;

            }

        }

        function obtenerImagen() {

            return urlTemporal ||
                (original && !fueRetirada()
                    ? original
                    : "");

        }

        function actualizarVista() {

            const fuente = obtenerImagen();

            if (fuente) {

                imagen.src = fuente;

                imagen.hidden = false;

                texto.hidden = true;

                quitar.hidden = false;

            } else {

                imagen.removeAttribute("src");

                imagen.hidden = true;

                texto.hidden = false;

                quitar.hidden = true;

            }

            if (restaurar) {

                restaurar.hidden = !(
                    original &&
                    (urlTemporal || fueRetirada())
                );

            }

        }

        ranuras.push({
            numero: numero,
            ocupada: () => Boolean(obtenerImagen())
        });

        archivo.addEventListener("change", () => {

            eliminarTemporal();

            const foto = archivo.files[0];

            if (!foto) {

                actualizarVista();

                actualizarPrincipal();

                return;

            }

            const formatos = [
                "image/jpeg",
                "image/png",
                "image/webp"
            ];

            if (
                (foto.type && !formatos.includes(foto.type)) ||
                foto.size > 5 * 1024 * 1024
            ) {

                alert(
                    "Selecciona una imagen JPG, PNG o WEBP " +
                    "de máximo 5 MB."
                );

                archivo.value = "";

                actualizarVista();

                actualizarPrincipal();

                return;

            }

            if (campoQuitar) {

                campoQuitar.value = "0";

            }

            urlTemporal = URL.createObjectURL(foto);

            actualizarVista();

            actualizarPrincipal();

        });

        quitar.addEventListener("click", () => {

            archivo.value = "";

            eliminarTemporal();

            if (campoQuitar) {

                campoQuitar.value = "1";

            }

            actualizarVista();

            actualizarPrincipal();

        });

        if (restaurar) {

            restaurar.addEventListener("click", () => {

                archivo.value = "";

                eliminarTemporal();

                if (campoQuitar) {

                    campoQuitar.value = "0";

                }

                actualizarVista();

                actualizarPrincipal();

            });

        }

        actualizarVista();

    });

    actualizarPrincipal();

});
