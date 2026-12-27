// A 1999 machine backed by a local Docker container, instead of an OpenReward session.
//
// FORK NOTE (y2k dataroom review): everything else in this repository is the upstream plugin at
// the commit in config.toml, unmodified.  Upstream can only reach a Retro1999 machine through
// OpenReward's session API; here the same machine runs in Docker on this computer
// (generalreasoning/retro-1999-free, Red Hat Linux 6.1, i386, clock starting 31 December 1999),
// with the projected dataroom bind-mounted at /root/mail.
//
// The tool surface is the OpenReward CLIToolset's (openreward/environments/_sandbox_tools.py):
// bash, glob, grep, ls, read, write, edit, with the same output shapes — src/adapters.ts turns
// them back into stock OpenCode's text, exactly as it does for a hosted machine.

import { spawn } from "node:child_process";
import * as posix from "node:path/posix";

import { CLI_TOOLSET_PARAMS, type EnvBlock } from "./adapters";
import { SessionGone, type ToolResult } from "./openreward";

/** Default bash timeout, matching OpenReward's sandbox.run. */
const BASH_TIMEOUT = 300;

export interface DockerOptions {
  /** Image that is the 1999 machine, e.g. generalreasoning/retro-1999-free. */
  image: string;
  /** Docker platform, e.g. linux/386. */
  platform?: string;
  /** Host directory bind-mounted as the machine's workdir (the dataroom lives under it). */
  mount: string;
  /** Working directory in the machine: the prompt's working directory, /root. */
  workdir?: string;
  /** Container name: how the machine is found (docker exec / y2k machine status). */
  container: string;
}

interface ExecResult {
  output: string;
  bytes: Buffer;
  code: number;
  timedOut: boolean;
}

const shq = (s: string) => (/^[\w@%+=:,./-]+$/.test(s) ? s : `'${s.replace(/'/g, `'"'"'`)}'`);

/** Run a docker command, collecting stdout and stderr together. */
function docker(
  args: string[],
  opts: { input?: string | Buffer; timeout?: number; signal?: AbortSignal } = {},
): Promise<ExecResult> {
  return new Promise((resolve, reject) => {
    const child = spawn("docker", args, { stdio: ["pipe", "pipe", "pipe"] });
    const chunks: Buffer[] = [];
    let timedOut = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const stop = () => {
      if (child.exitCode === null) child.kill("SIGKILL");
    };
    if (opts.signal) {
      if (opts.signal.aborted) stop();
      else opts.signal.addEventListener("abort", stop, { once: true });
    }
    if (opts.timeout) {
      timer = setTimeout(() => {
        timedOut = true;
        stop();
      }, opts.timeout * 1000);
    }

    child.stdout.on("data", (c: Buffer) => chunks.push(c));
    child.stderr.on("data", (c: Buffer) => chunks.push(c));
    child.on("error", (e) => {
      if (timer) clearTimeout(timer);
      reject(e);
    });
    child.on("close", (code) => {
      if (timer) clearTimeout(timer);
      const bytes = Buffer.concat(chunks);
      resolve({ output: bytes.toString("utf8"), bytes, code: code ?? 124, timedOut });
    });

    child.stdin.on("error", () => {});
    child.stdin.end(opts.input ?? "");
  });
}

export class DockerSession {
  readonly options: DockerOptions;
  sid?: string;
  /** Set when the container is gone (removed underneath us). */
  gone?: string;

  constructor(options: DockerOptions) {
    this.options = options;
  }

  private get workdir(): string {
    return this.options.workdir ?? "/root";
  }

  /** Start the machine: a fresh container from the image, with the mount at workdir. */
  async start(): Promise<void> {
    const o = this.options;
    if (!o.image || !o.mount || !o.container)
      throw new Error("docker machine: image, mount and container are required");
    await docker(["rm", "-f", o.container]).catch(() => {});
    const args = ["run", "-d", "--name", o.container, "--hostname", "localhost", "--workdir", this.workdir];
    if (o.platform) args.push("--platform", o.platform);
    // 1999 `sleep` has no "infinity": it is only the container's idle command.
    args.push("-v", `${o.mount}:${this.workdir}`, o.image, "sleep", "2147483647");
    const res = await docker(args);
    if (res.code !== 0) throw new Error(`docker machine did not start: ${res.output.trim()}`);
    this.sid = o.container;
  }

  /** The machine's tools: the CLIToolset's, which is what this session provides. */
  async tools(): Promise<Record<string, string[]>> {
    return { ...CLI_TOOLSET_PARAMS };
  }

  async stop(): Promise<void> {
    await docker(["rm", "-f", this.options.container]).catch(() => {});
  }

  /** Run a shell command in the machine. */
  private async run(
    command: string,
    opts: { input?: string | Buffer; timeout?: number; signal?: AbortSignal } = {},
  ): Promise<ExecResult> {
    const res = await docker(
      ["exec", "-i", "--workdir", this.workdir, this.options.container, "/bin/bash", "-c", command],
      opts,
    );
    if (/No such container/i.test(res.output)) {
      this.gone = `the machine (${this.options.container}) was removed`;
      throw new SessionGone(this.gone);
    }
    return res;
  }

  async call(name: string, input: Record<string, unknown> = {}, signal?: AbortSignal): Promise<ToolResult> {
    if (this.gone) throw new SessionGone(this.gone);
    switch (name) {
      case "bash":
        return await this.bash(input, signal);
      case "glob":
        return await this.glob(input, signal);
      case "grep":
        return await this.grep(input, signal);
      case "ls":
        return await this.ls(input, signal);
      case "read":
        return await this.read(input, signal);
      case "write":
        return await this.write(input, signal);
      case "edit":
        return await this.edit(input, signal);
      default:
        return { ok: false, blocks: [], error: `This environment does not provide the "${name}" tool.` };
    }
  }

  // -- tools, as openreward/environments/_sandbox_tools.py does them -----------

  private text(text: string): ToolResult {
    const blocks: EnvBlock[] = [{ type: "text", text }];
    return { ok: true, blocks };
  }

  private async bash(input: Record<string, unknown>, signal?: AbortSignal): Promise<ToolResult> {
    const command = String(input.command ?? "").trim();
    const timeout = input.timeout != null ? Number(input.timeout) : BASH_TIMEOUT;
    const { output, code, timedOut } = await this.run(command, { timeout, signal });
    const notes: string[] = [];
    if (timedOut) notes.push(`command hit the ${timeout}s time limit and was killed`);
    const suffix = notes.length ? `\n\n[${notes.join("; ")}]` : "";
    return this.text(`${output}\n\n(exit ${code})${suffix}`);
  }

  private async glob(input: Record<string, unknown>, signal?: AbortSignal): Promise<ToolResult> {
    const path = String(input.path ?? ".");
    const pattern = String(input.pattern ?? "");
    const cmd = `find ${shq(path)} -name ${shq(pattern)} -type f | sort`;
    const { output, code } = await this.run(cmd, { signal });
    return this.text(`${output}\n\n(exit ${code})`);
  }

  private async grep(input: Record<string, unknown>, signal?: AbortSignal): Promise<ToolResult> {
    const path = String(input.path ?? ".");
    const pattern = String(input.pattern ?? "");
    const include = input.include ? String(input.include) : "";
    const cmd = include
      ? `find ${shq(path)} -name ${shq(include)} -type f -exec grep -Hn -- ${shq(pattern)} {} \\;`
      : `grep -r -n -- ${shq(pattern)} ${shq(path)}`;
    const { output, code } = await this.run(cmd, { signal });
    return this.text(`${output}\n\n(exit ${code})`);
  }

  private async ls(input: Record<string, unknown>, signal?: AbortSignal): Promise<ToolResult> {
    const path = String(input.path ?? ".");
    const { output, code } = await this.run(`ls -la ${shq(path)}`, { signal });
    return this.text(`${output}\n\n(exit ${code})`);
  }

  private async read(input: Record<string, unknown>, signal?: AbortSignal): Promise<ToolResult> {
    const file = String(input.file_path ?? "");
    const offset = input.offset != null ? Number(input.offset) : undefined;
    const limit = input.limit != null ? Number(input.limit) : undefined;
    if (offset && limit) {
      const { output, code } = await this.run(`sed -n '${offset},${offset + limit}p' ${shq(file)} | cat -n`, {
        signal,
      });
      return this.text(`${output}\n\n(exit ${code})`);
    }
    if (offset) {
      const { output, code } = await this.run(`tail -n +${offset} ${shq(file)} | cat -n`, { signal });
      return this.text(`${output}\n\n(exit ${code})`);
    }
    if (limit) {
      const { output, code } = await this.run(`head -n ${limit} ${shq(file)} | cat -n`, { signal });
      return this.text(`${output}\n\n(exit ${code})`);
    }
    const { output: raw, bytes, code } = await this.run(`cat -- ${shq(file)}`, { signal });
    if (code !== 0) return this.text(`Error reading file: ${raw.trim()}`);
    let content: string;
    try {
      // download_text decodes UTF-8 and fails on anything else, as here.
      content = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    } catch (e) {
      return this.text(`Error reading file: ${e instanceof Error ? e.message : String(e)}`);
    }
    const lines = content.split(/\r\n|\r|\n/);
    if (lines.length && lines[lines.length - 1] === "") lines.pop();
    let numbered = lines.map((line, i) => `${i + 1}\t${line}`).join("\n");
    if (content.endsWith("\n") && numbered) numbered += "\n";
    return this.text(`${numbered}\n\n(exit 0)`);
  }

  /** Write content to a path in the machine, creating parent directories. */
  private async put(file: string, content: string): Promise<ExecResult> {
    const body = content.endsWith("\n") ? content : `${content}\n`;
    const parent = posix.dirname(file);
    return await this.run(`mkdir -p ${shq(parent)} && cat > ${shq(file)}`, { input: body });
  }

  private async write(input: Record<string, unknown>, signal?: AbortSignal): Promise<ToolResult> {
    const file = String(input.file_path ?? "");
    const { output, code } = await this.put(file, String(input.content ?? ""));
    if (code !== 0) return this.text(`Error writing file: ${output.trim()}`);
    return this.text(`Successfully wrote to ${file}\n\n(exit 0)`);
  }

  private async edit(input: Record<string, unknown>, signal?: AbortSignal): Promise<ToolResult> {
    const file = String(input.file_path ?? "");
    const oldString = String(input.old_string ?? "");
    const newString = String(input.new_string ?? "");
    const replaceAll = Boolean(input.replace_all);
    const { output: raw, bytes, code } = await this.run(`cat -- ${shq(file)}`, { signal });
    if (code !== 0) return this.text(`Error editing file: ${raw.trim()}`);
    let content: string;
    try {
      content = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    } catch (e) {
      return this.text(`Error editing file: ${e instanceof Error ? e.message : String(e)}`);
    }
    const count = content.split(oldString).length - 1;
    if (count === 0) return this.text(`Error: old_string not found in ${file}`);
    if (!replaceAll && count > 1)
      return this.text(
        `Error: old_string appears ${count} times in ${file}. Must be unique unless replace_all=true.`,
      );
    const next = replaceAll ? content.split(oldString).join(newString) : content.replace(oldString, newString);
    const { output, code: putCode } = await this.put(file, next);
    if (putCode !== 0) return this.text(`Error editing file: ${output.trim()}`);
    return this.text(`Successfully edited ${file}\n\n(exit 0)`);
  }
}
