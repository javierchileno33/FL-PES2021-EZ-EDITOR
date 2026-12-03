# FL 2027 / PES 2021 Mega Editor (PES 2021 Editor AIo)

Editor todo-en-uno para **SP Football Life 2027** (y preparado para **SP Football Life 2026** y **eFootball PES 2021** con intercompatibilidad), inspirado en **PES Editor AIo (PES 6)** y apoyado en las bases técnicas de **FL Mod Studio** ([Matozanato/FootballLife-new-leagues](https://github.com/Matozanato/FootballLife-new-leagues)) y **blue41 PES2021 Mod Studio** ([LimaDiogenes/blue41_PES2021_MOD_STUDIO](https://github.com/LimaDiogenes/blue41_PES2021_MOD_STUDIO)).

Documentación técnica y hallazgos de ingeniería inversa en: [FL-PES-2021-CONOCIMIENTO](https://github.com/javierchileno33/FL-PES-2021-CONOCIMIENTO).

## Descarga / Download
Descarga el ejecutable listo para usar (`PES2021.Editor.AIo.<ver>.exe`) desde la sección **[Releases](https://github.com/javierchileno33/FL-2027-PES-2021--MEGA-EDITOR/releases/latest)** (no requiere instalación).

## Características (v0.1.5 — SP Football Life 2027)
- **Selector inicial de juego**: elige al abrir entre **SP Football Life 2027**, **SP Football Life 2026** o **eFootball PES 2021** (Fase 2), cada uno con sus propias carpetas, caché y respaldos.
- **Integración directa con FL Mod Studio y Sider**: lee en vivo respetando la prioridad de `sider.ini` (`livecpk` → `download/*.cpk` → `Data/*.cpk`), detectando mundos construidos, ligas nuevas, escudos actualizados y kits mapeados en `content/kits/map.txt`. Atajo **`F5`** para recargar al instante.
- **Equipos y Ligas**: árbol agrupado por ligas reales y selecciones por confederación (ES/EN), carga permanente de escudos reales en segundo plano con invalidación automática ante cambios de `livecpk`, edición de nombre/abreviatura/estadio, intercambio de cupo y movimiento entre ligas.
- **Plantilla, Táctica y Jugadores**:
  - 11 titulares reales desde el Game Plan de `EDIT00000000` (destacados en verde en la tabla), con respaldo automático por rol si no hay `EDIT00000000`.
  - Cancha táctica 2D interactiva: arrastra jugadores con el mouse, cambia la táctica con formaciones predefinidas (`4-3-3`, `4-2-3-1`, `4-4-2`, `3-5-2`, `3-4-3`, `5-3-2`, `4-1-4-1`, `4-1-2-1-2`, `4-2-2-2`) y edita el rol de cada titular (clic derecho en cancha o selector inferior).
  - Editor completo de jugador con tooltips explicativos (ES/EN) en las **25 habilidades**, **13 posiciones (`A/B/C`)** y **48 skills**.
- **Kits**: explorador de kits de Sider (`content/kits`, `content/kit-server`) y CPK/`livecpk`, vista previa **2D por delante y por detrás** + vista UV completa, exportación a PNG y reemplazo seguro a `.ftex` con backup automático.
- **Guardado híbrido y seguro**: escribe en `SiderAddons\livecpk\PES21EditorAIo` y/o re-cifra `EDIT00000000`, creando siempre respaldos con fecha antes de sobrescribir.

## Requisitos y ejecución desde código
- Python 3.11+ con `PySide6`, `Pillow`, `numpy` (y `PyInstaller` para compilar `.exe`).

```powershell
python run_editor.py
```

## Pruebas automáticas (sobre copias temporales)
```powershell
python tests/selftest.py
```

## Compilar ejecutable (`.exe`)
```powershell
python -m PyInstaller --noconfirm --onefile --windowed --name "PES2021.Editor.AIo.0.1.5" run_editor.py
```
