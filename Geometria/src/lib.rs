//! Geometría del CAD de DentalCore: el núcleo geométrico de Apex DentalCraft (GPL-3.0), sin su interfaz.
//! Las rutas internas (`crate::geometry::…`, `crate::core::…`) son las de Apex, así los archivos quedan como vienen.
//! `puente`, `corte` y `web` son nuestros: el póntico y la fusión sobre las funciones de Apex, la sección del corte, y la fachada para el navegador (sólo al compilar a WebAssembly).
pub mod carilla;
pub mod core;
pub mod corte;
#[cfg(not(target_arch = "wasm32"))]
pub mod ffi;
pub mod geometry;
pub mod puente;
#[cfg(target_arch = "wasm32")]
pub mod web;

