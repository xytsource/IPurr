# IPurr

**Organizador local de direcciones IP para Windows, con un gato un poco cansado de trabajar.**

Una herramienta compacta para soporte informático, redes y CCTV. Permite
guardar direcciones, puertos y notas y abrirlas en el navegador predeterminado.

[English](README.md) · [Licencia](LICENSE) · [Historial](CHANGELOG.md)

![IPurr en modo oscuro con datos ficticios de demostración](docs/preview.png)

## Características

- Gestión de IPv4 e IPv6, grupos, favoritos, búsqueda y ordenamiento.
- Nombres, puertos HTTP/HTTPS y notas.
- Agregar, editar, mover y eliminar registros con confirmaciones y deshacer.
- Abrir direcciones y copiar IP o URL.
- Interfaz en inglés y español, temas claro/oscuro y ventana redimensionable.
- Gato de pixel art con animaciones y comentarios opcionales.
- Bóveda local cifrada, recuperación de la versión anterior y respaldos cifrados.

## Inicio

IPurr está en vista previa pública (v0.1.5). Revisa el funcionamiento con datos
ficticios y conserva respaldos antes de usarlo como inventario importante.

Si hay un ZIP aprobado en **Releases**, extrae su contenido y ejecuta
`IPurr.exe`. El ejecutable compilado no requiere instalar Python. Necesita el runtime
Microsoft Visual C++ v14 x64, instalado por separado si no está disponible
o está desactualizado ([descarga oficial](https://aka.ms/vc14/vc_redist.x64.exe)).
Lee las condiciones de distribución del binario incluidas en el ZIP antes de usarlo.
Si todavía no hay un binario publicado, puedes ejecutar el código fuente:

1. Instala Python 3.14.11 x64 con el lanzador de Python. Se crea un entorno local separado `.venv314`.
2. Descarga o clona el repositorio.
3. Ejecuta `scripts/demo.bat` para probarlo con datos ficticios que no se almacenan.
4. Ejecuta `scripts/run.bat` para abrir tu inventario personal.
5. Ejecuta `scripts/test.bat` para verificar las pruebas automatizadas.

Los scripts de Windows están en la carpeta `scripts/`. Puedes abrirlos desde el Explorador de archivos o desde CMD. `scripts/setup.bat` prepara el entorno local; los demás scripts lo invocan automáticamente cuando lo necesitan.

Para compilar, ejecuta `scripts/build.bat`. El EXE queda en `dist\IPurr.exe`.
Utiliza `scripts/package.bat` solo para preparar la revisión de distribución.
Consulta [el proceso de publicación](docs/RELEASE.md) antes de distribuirlo.

## Uso

- `+` junto a Grupos: agrega grupos.
- `⋯` junto a Grupos: renombra, reordena o elimina el grupo seleccionado.
- Nueva IP: registra dirección, nombre, protocolo, puerto y nota.
- Estrella: agrega o quita favoritos.
- Doble clic sobre el registro: edita.
- `⋯` o clic derecho en un registro: editar, mover, copiar o eliminar.
- IR / GO: abre la URL en el navegador predeterminado.
- Sol/luna y EN/ES: cambia tema e idioma.
- Maximizar/restaurar: utiliza el área útil de la pantalla.
- Clic sobre el gato: muestra una frase sorpresa. Clic derecho: permite silenciarlo.

## Privacidad

La bóveda cifrada se almacena en `%LOCALAPPDATA%\XYTSOURCE\IPurr`, no dentro
del repositorio ni junto al EXE. DPAPI protege los datos en reposo para el
usuario de Windows; no los protege frente a software que se ejecute en una
sesión ya desbloqueada. Las preferencias de interfaz no están cifradas.

Exporta un respaldo cifrado para trasladar el inventario a otro equipo.
Los respaldos utilizan AES-256-GCM y scrypt. No existe recuperación de una
contraseña de respaldo olvidada.

IPurr no almacena credenciales de acceso a equipos ni envía telemetría.
Los nombres, notas y direcciones pueden ser sensibles: no guardes contraseñas
en las notas ni publiques respaldos o inventarios reales. El navegador
puede conservar su propio historial.

## Licencia y colaboración

MIT · XYTSOURCE. Los componentes de terceros conservan sus licencias.
Consulta [los avisos](THIRD_PARTY_NOTICES.md) y [la guía de colaboración](CONTRIBUTING.md).
