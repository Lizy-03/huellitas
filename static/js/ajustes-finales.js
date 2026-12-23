document.addEventListener("DOMContentLoaded", () => {
    // Delegate the click: message rows may be replaced during automatic polling.
    if (typeof HTMLDialogElement === "undefined" ||
        !HTMLDialogElement.prototype.showModal) return;

    const dialogo = document.createElement("dialog");
    dialogo.className = "imagen-ampliada-huellitas";
    dialogo.setAttribute("aria-label", "Imagen ampliada");

    const cerrar = document.createElement("button");
    cerrar.type = "button";
    cerrar.className = "boton-perfil-secundario";
    cerrar.textContent = "Cerrar";
    cerrar.autofocus = true;

    const imagen = document.createElement("img");
    const aviso = document.createElement("p");
    aviso.setAttribute("role", "status");
    aviso.hidden = true;

    dialogo.append(cerrar, imagen, aviso);
    document.body.append(dialogo);

    let enlaceOriginal = null;

    function mostrarError() {
        imagen.hidden = true;
        aviso.textContent = "La imagen no está disponible.";
        aviso.hidden = false;
    }

    cerrar.addEventListener("click", () => dialogo.close());
    imagen.addEventListener("load", () => {
        if (!dialogo.open) return;
        imagen.hidden = false;
        aviso.hidden = true;
    });
    imagen.addEventListener("error", () => {
        if (dialogo.open) mostrarError();
    });
    dialogo.addEventListener("click", evento => {
        if (evento.target === dialogo) {
            const limite = dialogo.getBoundingClientRect();
            if (evento.clientX < limite.left || evento.clientX > limite.right ||
                evento.clientY < limite.top || evento.clientY > limite.bottom) {
                dialogo.close();
            }
        }
    });
    dialogo.addEventListener("close", () => {
        imagen.removeAttribute("src");
        if (enlaceOriginal?.isConnected) enlaceOriginal.focus();
        enlaceOriginal = null;
    });
    document.addEventListener("click", evento => {
        const enlace = evento.target.closest("a[data-ampliar-imagen]");
        if (!enlace || evento.defaultPrevented || evento.button !== 0 ||
            evento.ctrlKey || evento.metaKey || evento.shiftKey || evento.altKey) return;

        const url = new URL(enlace.href);
        if (url.origin !== location.origin || dialogo.open) return;

        evento.preventDefault();
        enlaceOriginal = enlace;
        imagen.alt = enlace.querySelector("img")?.alt || "Imagen ampliada";
        imagen.hidden = true;
        aviso.textContent = "Cargando imagen…";
        aviso.hidden = false;
        dialogo.showModal();
        imagen.src = url.href;
    });
});
