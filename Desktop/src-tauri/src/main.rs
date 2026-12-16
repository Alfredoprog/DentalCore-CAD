// La ventana del CAD: carga el front empaquetado y arranca el Motor como proceso hijo.
//
// EL TRANSPORTE NO ES HTTP. El front le habla a un protocolo propio, `motor://` (en Windows `http://motor.localhost`),
// que atiende este proceso; el Motor recibe una línea JSON por stdin y contesta una por stdout. Ningún puerto queda
// abierto en la máquina del consultorio. Las rutas son las mismas que atiende el plugin de Vite en desarrollo
// (`Frontend/vite/motor.ts`), así que el front sólo cambia la base:
//
//   POST /motor                               {op, args}  → la respuesta del Motor
//   POST /motor/subir?caso=<id>&nombre=<arch> bytes       → {carpeta}
//   GET  /motor/archivos/<nombre>                         → un archivo de la salida (sólo el nombre, sin carpetas)
//   POST /motor/mostrar                       {ruta}      → abre la carpeta en el Finder o el Explorador
//   GET  /motor/version                                   → {actual, nueva: {version, notas} | null}
//   POST /motor/actualizar                                → baja la versión nueva, verifica su firma, la instala y
//                                                           reabre la app
//
// NO HAY TIEMPO LÍMITE: voxelizar una corona son minutos. Lo que se detecta es que el proceso se MUERA (sin memoria lo
// mata el sistema): todo pedido pendiente se contesta con las últimas líneas de stderr, que es donde está la razón.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::collections::HashMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::{Arc, Mutex, OnceLock};
use std::thread;

use tauri::http::{header, Request, Response, StatusCode};
use tauri::{Manager, UriSchemeResponder};

/// Quien espera la respuesta de un pedido: la pantalla (protocolo `motor://`) o el puente del chat. Recibe la línea
/// JSON que contestó el Motor.
type Respondedor = Box<dyn FnOnce(Vec<u8>) + Send>;
type Pendientes = Arc<Mutex<HashMap<u64, Respondedor>>>;

/// El registro de la app (`<datos de la app>/registro.txt`): cada pedido al Motor y cómo terminó. Es lo que se pide
/// cuando alguien reporta un error en un equipo que no es el nuestro. Sin datos del caso: la ruta y el resultado.
static REGISTRO: OnceLock<Mutex<std::fs::File>> = OnceLock::new();

/// LA VERSIÓN NUEVA, si la hay. Se busca una vez al abrir (sólo instalada, no en `tauri dev`) contra el `latest.json`
/// de la última versión publicada en GitHub (`tauri.conf.json` → `plugins.updater`); el paquete viene firmado con la
/// clave del proyecto y el plugin lo rechaza si la firma no es la de la clave pública de la configuración. No se
/// instala sola: la pantalla lo ofrece y la persona decide (un diseño a medio hacer no se cierra sin preguntar).
static NUEVA: Mutex<Option<tauri_plugin_updater::Update>> = Mutex::new(None);

fn buscar_version_nueva(app: tauri::AppHandle) {
    use tauri_plugin_updater::UpdaterExt;
    tauri::async_runtime::spawn(async move {
        let r = match app.updater() {
            Ok(u) => u.check().await,
            Err(e) => Err(e),
        };
        match r {
            Ok(Some(u)) => {
                registrar(&format!("versión nueva disponible: {}", u.version));
                *NUEVA.lock().unwrap() = Some(u);
            }
            Ok(None) => registrar("al día"),
            // sin red, o el repositorio todavía privado: la app anda igual
            Err(e) => registrar(&format!("no se pudo buscar versión nueva: {e}")),
        }
    });
}

fn atender_version(ruta: &str, app: &tauri::AppHandle, responder: UriSchemeResponder) {
    if ruta == "/motor/version" {
        let nueva = NUEVA.lock().unwrap().as_ref().map(|u| serde_json::json!({ "version": u.version, "notas": u.body }));
        let v = serde_json::json!({ "ok": true, "resultado": { "actual": app.package_info().version.to_string(), "nueva": nueva } });
        return responder.respond(json(StatusCode::OK, v.to_string().into_bytes(), "application/json"));
    }
    let Some(u) = NUEVA.lock().unwrap().clone() else {
        return responder.respond(negativa("no hay una versión nueva para instalar"));
    };
    registrar(&format!("instalando {}", u.version));
    match tauri::async_runtime::block_on(u.download_and_install(|_, _| {}, || {})) {
        // en Windows el instalador ya cerró la app; en Mac se reemplazó el paquete y se reabre
        Ok(()) => app.restart(),
        Err(e) => {
            registrar(&format!("no se pudo instalar {}: {e}", u.version));
            responder.respond(negativa(&format!("no se pudo instalar la versión {}: {e}", u.version)))
        }
    }
}

fn registrar(texto: &str) {
    if let Some(f) = REGISTRO.get() {
        let segundos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
        let _ = writeln!(f.lock().unwrap(), "{segundos} {texto}");
    }
}

struct Motor {
    programa: PathBuf,
    argumentos: Vec<String>,
    carpeta: PathBuf,
    entorno: Vec<(String, String)>,
    salida: PathBuf,
    hijo: Option<(Child, ChildStdin)>,
    n: u64,
    pendientes: Pendientes,
    stderr: Arc<Mutex<Vec<String>>>,
}

fn json(estado: StatusCode, cuerpo: Vec<u8>, tipo: &str) -> Response<Vec<u8>> {
    Response::builder()
        .status(estado)
        .header(header::CONTENT_TYPE, tipo)
        .header(header::ACCESS_CONTROL_ALLOW_ORIGIN, "*")
        .header(header::ACCESS_CONTROL_ALLOW_HEADERS, "*")
        .header(header::ACCESS_CONTROL_ALLOW_METHODS, "GET, POST, OPTIONS")
        .body(cuerpo)
        .unwrap()
}

fn linea_negativa(texto: &str) -> Vec<u8> {
    serde_json::json!({ "ok": false, "error": texto }).to_string().into_bytes()
}

fn negativa(texto: &str) -> Response<Vec<u8>> {
    json(StatusCode::OK, linea_negativa(texto), "application/json")
}

/// La pantalla espera la respuesta como una respuesta del protocolo `motor://`.
fn a_la_pantalla(responder: UriSchemeResponder) -> Respondedor {
    Box::new(move |linea| responder.respond(json(StatusCode::OK, linea, "application/json")))
}

impl Motor {
    fn arrancar(&mut self) -> Result<&mut ChildStdin, String> {
        // un Motor que murió (sin memoria, un segfault nativo) se descarta: este pedido levanta uno nuevo
        if matches!(self.hijo.as_mut().map(|(h, _)| h.try_wait()), Some(Ok(Some(_)))) {
            self.hijo = None;
        }
        if self.hijo.is_none() {
            let mut c = Command::new(&self.programa);
            c.args(&self.argumentos)
                .arg("--salida")
                .arg(&self.salida)
                .current_dir(&self.carpeta)
                .envs(self.entorno.iter().cloned())
                .stdin(Stdio::piped())
                .stdout(Stdio::piped())
                .stderr(Stdio::piped());
            #[cfg(windows)]
            {
                use std::os::windows::process::CommandExt;
                c.creation_flags(0x0800_0000); // CREATE_NO_WINDOW: sin consola negra al lado de la ventana
            }
            registrar(&format!("arranca el Motor: {}", self.programa.display()));
            let mut hijo = c
                .spawn()
                .map_err(|e| format!("no arranca el Motor ({}): {e}", self.programa.display()))?;
            let stdin = hijo.stdin.take().unwrap();
            let stdout = hijo.stdout.take().unwrap();
            let stderr = hijo.stderr.take().unwrap();

            let errores = self.stderr.clone();
            thread::spawn(move || {
                for linea in BufReader::new(stderr).lines().map_while(Result::ok) {
                    eprintln!("  motor │ {linea}");
                    let mut e = errores.lock().unwrap();
                    e.push(linea);
                    let sobra = e.len().saturating_sub(40);
                    e.drain(..sobra);
                }
            });

            let pendientes = self.pendientes.clone();
            let errores = self.stderr.clone();
            thread::spawn(move || {
                for linea in BufReader::new(stdout).lines().map_while(Result::ok) {
                    if linea.trim().is_empty() {
                        continue;
                    }
                    let id = serde_json::from_str::<serde_json::Value>(&linea)
                        .ok()
                        .and_then(|v| v.get("id").and_then(|i| i.as_u64()));
                    if let Some(r) = id.and_then(|id| pendientes.lock().unwrap().remove(&id)) {
                        let ok = linea.contains("\"ok\": true") || linea.contains("\"ok\":true");
                        registrar(&format!("motor ← pedido {} {}", id.unwrap_or(0), if ok { "ok" } else { "negativa" }));
                        r(linea.into_bytes());
                    }
                }
                // stdout cerrado: el Motor murió. Lo que esperaba respuesta se entera de por qué.
                let causa = format!("el Motor terminó.\n{}", errores.lock().unwrap().join("\n"));
                registrar(&causa);
                for (_, r) in pendientes.lock().unwrap().drain() {
                    r(linea_negativa(&causa));
                }
            });
            self.hijo = Some((hijo, stdin));
        }
        Ok(&mut self.hijo.as_mut().unwrap().1)
    }

    fn pedir(&mut self, cuerpo: &[u8], responder: Respondedor) {
        let pedido: serde_json::Value = match serde_json::from_slice(cuerpo) {
            Ok(v) => v,
            Err(e) => return responder(linea_negativa(&format!("pedido ilegible: {e}"))),
        };
        self.n += 1;
        let id = self.n;
        registrar(&format!("motor → pedido {id} {}", pedido["op"].as_str().unwrap_or("?")));
        let linea = serde_json::json!({ "id": id, "op": pedido["op"], "args": pedido["args"] }).to_string() + "\n";
        self.pendientes.lock().unwrap().insert(id, responder);
        let escrito = self
            .arrancar()
            .and_then(|stdin| stdin.write_all(linea.as_bytes()).and_then(|_| stdin.flush()).map_err(|e| e.to_string()));
        if let Err(e) = escrito {
            // el proceso estaba muerto: se descarta y el próximo pedido levanta uno nuevo
            self.hijo = None;
            if let Some(r) = self.pendientes.lock().unwrap().remove(&id) {
                r(linea_negativa(&format!("sin Motor: {e}")));
            }
        }
    }

    fn cerrar(&mut self) {
        if let Some((mut hijo, stdin)) = self.hijo.take() {
            drop(stdin);
            let _ = hijo.kill();
        }
    }
}

/// Un id de caso alfanumérico y un nombre de archivo sin carpetas: nada sale de la salida.
fn nombre_seguro(nombre: &str) -> Option<&str> {
    let base = Path::new(nombre).file_name()?.to_str()?;
    (!base.is_empty() && !base.starts_with('.') && base == nombre).then_some(base)
}

fn parametro<'a>(consulta: &'a str, clave: &str) -> Option<String> {
    consulta.split('&').find_map(|par| {
        let (k, v) = par.split_once('=')?;
        (k == clave).then(|| decodificar(v))
    })
}

fn decodificar(s: &str) -> String {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        match b[i] {
            b'%' if i + 2 < b.len() => {
                if let Ok(x) = u8::from_str_radix(&s[i + 1..i + 3], 16) {
                    out.push(x);
                    i += 3;
                    continue;
                }
                out.push(b'%');
            }
            b'+' => out.push(b' '),
            c => out.push(c),
        }
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

/// Abre con el programa del sistema una carpeta (Finder, Explorador) o una dirección web (el navegador).
fn abrir_con_el_sistema(destino: impl AsRef<std::ffi::OsStr>) -> std::io::Result<()> {
    #[cfg(target_os = "macos")]
    let programa = "open";
    #[cfg(target_os = "windows")]
    let programa = "explorer";
    #[cfg(all(not(target_os = "macos"), not(target_os = "windows")))]
    let programa = "xdg-open";
    Command::new(programa).arg(destino).spawn().map(|_| ())
}

/// Un enlace a otro sitio (o un correo). La ventana sólo muestra el CAD: lo demás va al navegador o al programa de
/// correo del sistema. Lo propio es `tauri://localhost` y `http://tauri.localhost` (la app), `localhost:5281` (`tauri
/// dev`) y `motor://` / `http://motor.localhost` (el Motor).
fn es_externo(url: &tauri::Url) -> bool {
    match url.scheme() {
        "mailto" => true,
        "http" | "https" => !matches!(url.host_str(), Some("localhost" | "127.0.0.1" | "tauri.localhost" | "motor.localhost")),
        _ => false,
    }
}

/// Después de una descarga: el archivo marcado en el Finder o el Explorador, como hace un navegador.
fn mostrar_descarga(archivo: &Path) -> std::io::Result<()> {
    #[cfg(target_os = "macos")]
    return Command::new("open").arg("-R").arg(archivo).spawn().map(|_| ());
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        // `/select,` y la ruta van juntos y con comillas propias: con las de Rust, el Explorador no la encuentra
        return Command::new("explorer").raw_arg(format!("/select,\"{}\"", archivo.display())).spawn().map(|_| ());
    }
    #[cfg(all(not(target_os = "macos"), not(target_os = "windows")))]
    return abrir_con_el_sistema(archivo.parent().unwrap_or(archivo));
}

// ══ EL PUENTE DEL CHAT ══════════════════════════════════════════════════════════════════════
//
// El conector del asistente (`Integraciones/mcp/`) le habla al MISMO Motor que la ventana, así lo que se pide en el chat
// aparece en pantalla. Escucha sólo en 127.0.0.1, en un puerto que elige el sistema, y deja la dirección y una clave al
// azar en `<datos de la app>/puente.json`, que sólo puede leer el usuario. Sin la clave no atiende, y un pedido con
// `Origin` es de una página web, no del conector: se rechaza. Cada pedido llega a la pantalla como el evento
// `dentalcore-chat` (`Frontend/src/features/chat/chat.ts`). Lo mismo hace `Frontend/vite/motor.ts` en desarrollo.

static PUENTE: OnceLock<(PathBuf, String)> = OnceLock::new();

/// 256 bits al azar del sistema. En Windows no hay /dev/urandom y la biblioteca estándar no expone el generador del
/// sistema: ahí sale de las claves de `RandomState`, que el sistema siembra al azar en cada proceso (128 bits).
fn clave_al_azar() -> String {
    let mut b = [0u8; 32];
    if std::fs::File::open("/dev/urandom").and_then(|mut f| f.read_exact(&mut b)).is_err() {
        use std::hash::{BuildHasher, Hasher};
        for (i, trozo) in b.chunks_mut(8).enumerate() {
            let mut h = std::collections::hash_map::RandomState::new().build_hasher();
            h.write_usize(i);
            trozo.copy_from_slice(&h.finish().to_le_bytes());
        }
    }
    b.iter().map(|x| format!("{x:02x}")).collect()
}

fn escribir_puente(carpeta: &Path, base: &str, clave: &str) -> std::io::Result<PathBuf> {
    std::fs::create_dir_all(carpeta)?;
    let archivo = carpeta.join("puente.json");
    let mut opciones = std::fs::OpenOptions::new();
    opciones.write(true).create(true).truncate(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
        opciones.mode(0o600);
        if archivo.exists() {
            std::fs::set_permissions(&archivo, std::fs::Permissions::from_mode(0o600))?;
        }
    }
    let datos = serde_json::json!({ "base": base, "clave": clave, "origen": "escritorio", "pid": std::process::id() });
    opciones.open(&archivo)?.write_all(datos.to_string().as_bytes())?;
    Ok(archivo)
}

/// Al cerrar: se borra sólo si sigue siendo el nuestro (otra ventana o el servidor de desarrollo pudo escribir el suyo).
fn borrar_puente() {
    if let Some((archivo, clave)) = PUENTE.get() {
        let nuestro = std::fs::read_to_string(archivo).map(|t| t.contains(clave.as_str())).unwrap_or(false);
        if nuestro {
            let _ = std::fs::remove_file(archivo);
        }
    }
}

/// Comparación en tiempo constante: no deja adivinar la clave de a un carácter por lo que tarda en contestar.
fn misma_clave(a: &str, b: &str) -> bool {
    a.len() == b.len() && a.bytes().zip(b.bytes()).fold(0u8, |d, (x, y)| d | (x ^ y)) == 0
}

fn responder_http(s: &mut std::net::TcpStream, estado: &str, cuerpo: &[u8]) {
    let cabecera = format!(
        "HTTP/1.1 {estado}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        cuerpo.len()
    );
    let _ = s.write_all(cabecera.as_bytes()).and_then(|_| s.write_all(cuerpo)).and_then(|_| s.flush());
}

fn atender_chat(mut s: std::net::TcpStream, motor: Arc<Mutex<Motor>>, app: tauri::AppHandle, clave: &str) {
    let _ = s.set_read_timeout(Some(std::time::Duration::from_secs(30)));
    let Ok(copia) = s.try_clone() else { return };
    let mut lector = BufReader::new(copia);
    let mut primera = String::new();
    if lector.read_line(&mut primera).is_err() {
        return;
    }
    let (mut largo, mut autorizacion, mut de_una_pagina) = (0usize, String::new(), false);
    loop {
        let mut l = String::new();
        if lector.read_line(&mut l).unwrap_or(0) == 0 {
            break;
        }
        let l = l.trim_end();
        if l.is_empty() {
            break;
        }
        if let Some((k, v)) = l.split_once(':') {
            match k.trim().to_ascii_lowercase().as_str() {
                "content-length" => largo = v.trim().parse().unwrap_or(0),
                "authorization" => autorizacion = v.trim().trim_start_matches("Bearer ").to_string(),
                "origin" => de_una_pagina = true,
                _ => {}
            }
        }
    }
    if !primera.starts_with("POST /motor/chat ") || de_una_pagina || !misma_clave(&autorizacion, clave) {
        registrar("puente del chat: pedido rechazado (sin clave, de una página o ruta desconocida)");
        return responder_http(&mut s, "403 Forbidden", &linea_negativa("el puente del chat pide la clave de puente.json"));
    }
    if largo > 16 * 1024 * 1024 {
        return responder_http(&mut s, "413 Payload Too Large", &linea_negativa("pedido demasiado grande"));
    }
    let mut cuerpo = vec![0u8; largo];
    if lector.read_exact(&mut cuerpo).is_err() {
        return responder_http(&mut s, "400 Bad Request", &linea_negativa("pedido incompleto"));
    }

    // sin tiempo límite para la respuesta: voxelizar una corona son minutos
    let (tx, rx) = std::sync::mpsc::channel();
    motor.lock().unwrap().pedir(&cuerpo, Box::new(move |linea| {
        let _ = tx.send(linea);
    }));
    let linea = rx.recv().unwrap_or_else(|_| linea_negativa("el Motor no contestó"));

    let pedido: serde_json::Value = serde_json::from_slice(&cuerpo).unwrap_or_default();
    let respuesta: serde_json::Value = serde_json::from_slice(&linea).unwrap_or_default();
    let detalle = serde_json::json!({ "op": pedido["op"], "args": pedido["args"], "respuesta": respuesta });
    if let Some(ventana) = app.get_webview_window("principal") {
        let _ = ventana.eval(&format!("window.dispatchEvent(new CustomEvent('dentalcore-chat', {{ detail: {detalle} }}))"));
    }
    responder_http(&mut s, "200 OK", &linea);
}

fn abrir_puente(motor: Arc<Mutex<Motor>>, app: tauri::AppHandle, carpeta: &Path) -> std::io::Result<()> {
    let escucha = std::net::TcpListener::bind("127.0.0.1:0")?;
    let base = format!("http://127.0.0.1:{}", escucha.local_addr()?.port());
    let clave = clave_al_azar();
    let archivo = escribir_puente(carpeta, &base, &clave)?;
    let _ = PUENTE.set((archivo, clave.clone()));
    registrar(&format!("puente del chat en {base}"));
    let clave = Arc::new(clave);
    thread::spawn(move || {
        for s in escucha.incoming().flatten() {
            let (motor, app, clave) = (motor.clone(), app.clone(), clave.clone());
            thread::spawn(move || atender_chat(s, motor, app, &clave));
        }
    });
    Ok(())
}

fn atender(motor: &Arc<Mutex<Motor>>, pedido: Request<Vec<u8>>, responder: UriSchemeResponder) {
    if pedido.method() == "OPTIONS" {
        return responder.respond(json(StatusCode::NO_CONTENT, Vec::new(), "text/plain"));
    }
    let ruta = decodificar(pedido.uri().path());
    let consulta = pedido.uri().query().unwrap_or("").to_string();
    let mut m = motor.lock().unwrap();
    let salida = m.salida.clone();

    if let Some(nombre) = ruta.strip_prefix("/motor/archivos/") {
        let respuesta = match nombre_seguro(nombre).map(|n| salida.join(n)) {
            Some(f) if f.is_file() => {
                let mut bytes = Vec::new();
                match std::fs::File::open(&f).and_then(|mut a| a.read_to_end(&mut bytes)) {
                    Ok(_) => json(StatusCode::OK, bytes, "application/octet-stream"),
                    Err(e) => json(StatusCode::INTERNAL_SERVER_ERROR, e.to_string().into_bytes(), "text/plain"),
                }
            }
            _ => json(StatusCode::NOT_FOUND, b"no esta".to_vec(), "text/plain"),
        };
        return responder.respond(respuesta);
    }
    if ruta == "/motor/subir" {
        let caso = parametro(&consulta, "caso").unwrap_or_default();
        let nombre = parametro(&consulta, "nombre").unwrap_or_default();
        let caso_ok = !caso.is_empty() && caso.len() <= 64 && caso.chars().all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-');
        let Some(nombre) = nombre_seguro(&nombre).filter(|_| caso_ok) else {
            return responder.respond(negativa("subida inválida: falta el caso o el nombre del archivo"));
        };
        let carpeta = salida.join("casos").join(&caso);
        let r = std::fs::create_dir_all(&carpeta).and_then(|_| std::fs::write(carpeta.join(nombre), pedido.body()));
        let v = match r {
            Ok(_) => serde_json::json!({ "ok": true, "resultado": { "carpeta": carpeta } }),
            Err(e) => serde_json::json!({ "ok": false, "error": e.to_string() }),
        };
        return responder.respond(json(StatusCode::OK, v.to_string().into_bytes(), "application/json"));
    }
    if ruta == "/motor/mostrar" {
        let destino = serde_json::from_slice::<serde_json::Value>(pedido.body())
            .ok()
            .and_then(|v| v["ruta"].as_str().map(PathBuf::from));
        // sólo carpetas que el Motor escribió: nada de abrir rutas arbitrarias desde la página
        let v = match destino.filter(|d| d.starts_with(&salida) && d.exists()) {
            Some(d) => match abrir_con_el_sistema(&d) {
                Ok(_) => serde_json::json!({ "ok": true, "resultado": {} }),
                Err(e) => serde_json::json!({ "ok": false, "error": e.to_string() }),
            },
            None => serde_json::json!({ "ok": false, "error": "esa carpeta no es de la salida del CAD" }),
        };
        return responder.respond(json(StatusCode::OK, v.to_string().into_bytes(), "application/json"));
    }
    if ruta == "/motor" && pedido.method() == "POST" {
        let cuerpo = pedido.body().clone();
        return m.pedir(&cuerpo, a_la_pantalla(responder));
    }
    responder.respond(json(StatusCode::NOT_FOUND, b"ruta desconocida".to_vec(), "text/plain"));
}

fn main() {
    let motor: Arc<Mutex<Option<Arc<Mutex<Motor>>>>> = Arc::new(Mutex::new(None));
    let para_protocolo = motor.clone();
    let para_cierre = motor.clone();

    tauri::Builder::default()
        .plugin(tauri_plugin_updater::Builder::new().build())
        .register_asynchronous_uri_scheme_protocol("motor", move |ctx, pedido, responder| {
            let ruta = decodificar(pedido.uri().path());
            if ruta == "/motor/version" || (ruta == "/motor/actualizar" && pedido.method() == "POST") {
                let app = ctx.app_handle().clone();
                thread::spawn(move || atender_version(&ruta, &app, responder));
                return;
            }
            let m = para_protocolo.lock().unwrap().clone();
            match m {
                Some(m) => thread::spawn(move || atender(&m, pedido, responder)),
                None => thread::spawn(move || responder.respond(negativa("el Motor todavía no está listo"))),
            };
        })
        .setup(move |app| {
            // La salida es una carpeta del usuario, no temporal: ahí quedan los casos que se envían al laboratorio.
            let salida = app
                .path()
                .document_dir()
                .unwrap_or_else(|_| std::env::temp_dir())
                .join("DentalCore CAD");
            std::fs::create_dir_all(&salida)?;
            if let Ok(carpeta) = app.path().app_log_dir() {
                let _ = std::fs::create_dir_all(&carpeta);
                if let Ok(f) = std::fs::OpenOptions::new().create(true).append(true).open(carpeta.join("registro.txt")) {
                    let _ = REGISTRO.set(Mutex::new(f));
                }
            }
            registrar(&format!("abre DentalCore CAD {} · salida {}", env!("CARGO_PKG_VERSION"), salida.display()));

            let (programa, argumentos, carpeta, entorno) = if cfg!(debug_assertions) {
                // `tauri dev`: el Motor del repo, con su .venv, como en el plugin de Vite
                let raiz = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("..");
                let py = if cfg!(windows) { raiz.join(".venv/Scripts/python.exe") } else { raiz.join(".venv/bin/python") };
                (py, vec!["Motor/servidor.py".to_string()], raiz, Vec::new())
            } else {
                // instalado: el Motor congelado (PyInstaller) y la biblioteca, como recursos de la app
                let recursos = app.path().resource_dir()?;
                let exe = if cfg!(windows) { "motor.exe" } else { "motor" };
                let biblioteca = recursos.join("coronas");
                (
                    recursos.join("motor").join(exe),
                    Vec::new(),
                    recursos.join("motor"),
                    vec![("DENTALCORE_BIBLIOTECA".to_string(), biblioteca.to_string_lossy().into_owned())],
                )
            };
            // La ventana, desde su configuración, con lo que la configuración no puede decir. Sin esto, en Mac toda
            // descarga se cancela (wry sin manejador de descargas: los «Descargar STL» no hacían nada) y un enlace a
            // otra página o un `target="_blank"` no abre nada.
            let config = app
                .config()
                .app
                .windows
                .iter()
                .find(|w| w.label == "principal")
                .cloned()
                .ok_or("falta la ventana «principal» en tauri.conf.json")?;
            let descargas: Arc<Mutex<HashMap<String, PathBuf>>> = Arc::default();
            tauri::WebviewWindowBuilder::from_config(app, &config)?
                .on_navigation(|url| {
                    if es_externo(url) {
                        if let Err(e) = abrir_con_el_sistema(url.as_str()) {
                            registrar(&format!("no se pudo abrir {url}: {e}"));
                        }
                        return false;
                    }
                    true
                })
                .on_new_window(|url, _| {
                    if es_externo(&url) {
                        if let Err(e) = abrir_con_el_sistema(url.as_str()) {
                            registrar(&format!("no se pudo abrir {url}: {e}"));
                        }
                    }
                    tauri::webview::NewWindowResponse::Deny
                })
                .on_download(move |_, evento| {
                    // a la carpeta de descargas del sistema (sin pisar: «x (1).stl»), y al terminar, marcado en el Finder.
                    // En Mac el aviso de «terminó» no trae la ruta: se guarda la del pedido.
                    match evento {
                        tauri::webview::DownloadEvent::Requested { url, destination } => {
                            descargas.lock().unwrap().insert(url.to_string(), destination.clone());
                        }
                        tauri::webview::DownloadEvent::Finished { url, path, success } => {
                            let destino = path.or_else(|| descargas.lock().unwrap().remove(url.as_str()));
                            registrar(&format!("descarga {url}: {}", if success { "ok" } else { "falló" }));
                            if let (true, Some(p)) = (success, destino) {
                                let _ = mostrar_descarga(&p);
                            }
                        }
                        _ => {}
                    }
                    true
                })
                .build()?;

            let el_motor = Arc::new(Mutex::new(Motor {
                programa,
                argumentos,
                carpeta,
                entorno,
                salida,
                hijo: None,
                n: 0,
                pendientes: Arc::new(Mutex::new(HashMap::new())),
                stderr: Arc::new(Mutex::new(Vec::new())),
            }));
            *motor.lock().unwrap() = Some(el_motor.clone());
            if !cfg!(debug_assertions) {
                buscar_version_nueva(app.handle().clone());
            }
            // sin el puente la ventana anda igual: el chat no la encuentra y usa su propio Motor
            match app.path().app_data_dir() {
                Ok(datos) => {
                    if let Err(e) = abrir_puente(el_motor, app.handle().clone(), &datos) {
                        registrar(&format!("sin puente del chat: {e}"));
                    }
                }
                Err(e) => registrar(&format!("sin puente del chat: {e}")),
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("no se pudo armar la ventana")
        .run(move |_app, evento| {
            if let tauri::RunEvent::Exit = evento {
                borrar_puente();
                if let Some(m) = para_cierre.lock().unwrap().as_ref() {
                    m.lock().unwrap().cerrar();
                }
            }
        });
}
