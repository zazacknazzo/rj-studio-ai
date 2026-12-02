import AppKit
import Foundation

final class Launcher: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        DispatchQueue.global(qos: .userInitiated).async {
            let task = Process()
            let info = Bundle.main.infoDictionary ?? [:]
            guard let python = info["LiviaPython"] as? String,
                  let repo = info["LiviaRepository"] as? String,
                  let runtime = info["LiviaRuntimeSource"] as? String else {
                self.failed()
                return
            }
            task.executableURL = URL(fileURLWithPath: python)
            task.arguments = ["-m", "rj_studio_ai.console_launcher", "--repo", repo,
                              "--runtime-source", runtime, "--browser", "chrome"]
            var environment = ProcessInfo.processInfo.environment
            environment["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
            environment["PYTHONPATH"] = repo + "/src"
            task.environment = environment
            task.standardInput = FileHandle.nullDevice
            task.standardOutput = FileHandle.nullDevice
            task.standardError = FileHandle.nullDevice
            do {
                try task.run()
                task.waitUntilExit()
                if task.terminationStatus != 0 { self.failed() }
            } catch { self.failed() }
            DispatchQueue.main.async { NSApplication.shared.terminate(nil) }
        }
    }
    private func failed() {
        DispatchQueue.main.sync {
            NSApplication.shared.activate(ignoringOtherApps: true)
            let alert = NSAlert()
            alert.messageText = "Não foi possível abrir o console da Lívia."
            alert.informativeText = "Confirme que o ambiente local e os arquivos do projeto continuam neste computador. Nenhum pareamento foi apagado."
            alert.runModal()
        }
    }
}

let application = NSApplication.shared
let delegate = Launcher()
application.delegate = delegate
application.setActivationPolicy(.accessory)
application.run()
