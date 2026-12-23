document.addEventListener("DOMContentLoaded", () => {

    const archivo = document.getElementById("id_foto_perfil");
    const imagen = document.getElementById("vista-foto");
    const iniciales = document.getElementById("iniciales-perfil");
    const seleccionar = document.getElementById("seleccionar-foto");
    const quitar = document.getElementById("quitar-foto");
    const eliminar = document.getElementById("eliminar-foto");
    const error = document.getElementById("error-fotografia");

    if (!archivo) return;

    let urlTemporal = null;

    function liberarVistaPrevia() {

        if (urlTemporal) {
            URL.revokeObjectURL(urlTemporal);
            urlTemporal = null;
        }
    }

    function mostrarError(mensaje) {

        error.textContent = mensaje;
        error.hidden = !mensaje;
    }

    seleccionar.addEventListener("click", () => {
        archivo.click();
    });

    archivo.addEventListener("change", () => {

        const foto = archivo.files[0];

        if (!foto) return;

        const formatos = [
            "image/jpeg",
            "image/png",
            "image/webp"
        ];

        if (!formatos.includes(foto.type)) {

            mostrarError(
                "Selecciona una imagen JPG, PNG o WEBP."
            );

            archivo.value = "";
            restaurarFoto();
            return;
        }

        if (foto.size > 5 * 1024 * 1024) {

            mostrarError(
                "La fotografía no puede superar los 5 MB."
            );

            archivo.value = "";
            restaurarFoto();
            return;
        }

        liberarVistaPrevia();

        mostrarError("");

        urlTemporal = URL.createObjectURL(foto);

        imagen.src = urlTemporal;
        imagen.hidden = false;
        iniciales.hidden = true;

        eliminar.checked = false;

        quitar.hidden = false;
        seleccionar.textContent = "Cambiar foto";
    });

    const fotoOriginal = imagen.getAttribute("src");

    function restaurarFoto() {

        liberarVistaPrevia();

        if (fotoOriginal && !eliminar.checked) {

            imagen.src = fotoOriginal;
            imagen.hidden = false;
            iniciales.hidden = true;
            quitar.hidden = false;
            seleccionar.textContent = "Cambiar foto";

        } else {

            imagen.removeAttribute("src");
            imagen.hidden = true;
            iniciales.hidden = false;
            quitar.hidden = true;
            seleccionar.textContent = "Subir foto";
        }
    }

    quitar.addEventListener("click", () => {

        archivo.value = "";

        eliminar.checked = true;

        mostrarError("");

        restaurarFoto();
    });
});
