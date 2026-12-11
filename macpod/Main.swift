import AppKit
import Foundation
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let root = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/HKRadioPodcast")
let modes = ["serve","publish","update","retry","test-notify"]
let mode = CommandLine.arguments.dropFirst().first(where: { modes.contains($0) }) ?? "serve"
let proc = Process()
proc.executableURL = root.appendingPathComponent("venv/bin/python")
proc.arguments = ["-Bu",root.appendingPathComponent("host.py").path,mode]
let log = root.appendingPathComponent("service.log")
if !FileManager.default.fileExists(atPath: log.path) { FileManager.default.createFile(atPath: log.path, contents: nil) }
let fh = try FileHandle(forWritingTo: log)
fh.seekToEndOfFile()
proc.standardOutput = fh; proc.standardError = fh
try proc.run()
let child = proc
atexit { if child.isRunning {child.terminate()} }
proc.waitUntilExit()
exit(proc.terminationStatus)
