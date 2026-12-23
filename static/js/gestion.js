document.addEventListener("DOMContentLoaded", function () {

    document.querySelectorAll("[data-abrir-dialogo]")
        .forEach(function (boton) {

            boton.addEventListener("click", function () {

                const dialogo = document.getElementById(
                    boton.dataset.abrirDialogo
                );

                if (dialogo && !dialogo.open) {
                    dialogo.showModal();
                }

            });

        });

    document.querySelectorAll("[data-cerrar-dialogo]")
        .forEach(function (boton) {

            boton.addEventListener("click", function () {

                const dialogo = boton.closest("dialog");

                if (dialogo) {
                    dialogo.close();
                }

            });

        });

});
