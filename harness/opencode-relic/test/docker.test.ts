// The forked machine: src/docker.ts against the real generalreasoning/retro-1999-free image.
// Skipped when the image is not on this computer.

import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { renderToolOutput, toOpenCode } from "../src/adapters";
import { DockerSession, type DockerOptions } from "../src/docker";

const IMAGE = "generalreasoning/retro-1999-free";
const have = spawnSync("docker", ["image", "inspect", IMAGE], { stdio: "ignore" }).status === 0;

const text = (r: { blocks: { text?: string }[] }) => renderToolOutput(r.blocks as never);

describe.skipIf(!have)("docker machine", () => {
  const mount = mkdtempSync(join(tmpdir(), "y2k-docker-"));
  const opts: DockerOptions = {
    image: IMAGE,
    platform: "linux/386",
    mount,
    workdir: "/root",
    container: `y2k-relic-test-${process.pid}`,
  };
  const machine = new DockerSession(opts);

  beforeAll(async () => {
    writeFileSync(join(mount, "host.txt"), "from the host\n");
    await machine.start();
  });
  afterAll(async () => {
    await machine.stop();
  });

  test("the machine is 1999, and the mount is its /root", async () => {
    const out = text(await machine.call("bash", { command: "date; uname -r; cat /root/host.txt" }));
    expect(out).toContain("1999");
    expect(out).toContain("2.2.12-20");
    expect(out).toContain("from the host");
    expect(out).toMatch(/\n\n\(exit 0\)$/);
  });

  test("bash reports the exit code the way the CLIToolset does", async () => {
    expect(text(await machine.call("bash", { command: "exit 3" }))).toBe("\n\n(exit 3)");
    const out = text(await machine.call("bash", { command: "echo hi; echo err >&2" }));
    expect(out).toBe("hi\nerr\n\n\n(exit 0)");
  });

  test("write, read and edit return the CLIToolset's text", async () => {
    const wrote = await machine.call("write", { file_path: "/root/notes.txt", content: "one\ntwo\n" });
    expect(text(wrote)).toBe("Successfully wrote to /root/notes.txt\n\n(exit 0)");

    const read = await machine.call("read", { file_path: "/root/notes.txt" });
    expect(text(read)).toBe("1\tone\n2\ttwo\n\n\n(exit 0)");
    expect(toOpenCode("read", text(read), { path: "/root/notes.txt" })).toBe(
      "Read file /root/notes.txt, lines 1-2\n1: one\n2: two",
    );

    expect(text(await machine.call("edit", { file_path: "/root/notes.txt", old_string: "two", new_string: "2" }))).toBe(
      "Successfully edited /root/notes.txt\n\n(exit 0)",
    );
    expect(text(await machine.call("edit", { file_path: "/root/notes.txt", old_string: "nope", new_string: "x" }))).toBe(
      "Error: old_string not found in /root/notes.txt",
    );
    await machine.call("write", { file_path: "/root/twice.txt", content: "a\na\n" });
    expect(
      text(await machine.call("edit", { file_path: "/root/twice.txt", old_string: "a", new_string: "b" })),
    ).toBe("Error: old_string appears 2 times in /root/twice.txt. Must be unique unless replace_all=true.");
    await machine.call("edit", { file_path: "/root/twice.txt", old_string: "a", new_string: "b", replace_all: true });
    expect(text(await machine.call("read", { file_path: "/root/twice.txt" }))).toBe("1\tb\n2\tb\n\n\n(exit 0)");
  });

  test("read slices with offset and limit", async () => {
    await machine.call("write", { file_path: "/root/lines.txt", content: "l1\nl2\nl3\nl4\n" });
    const out = text(await machine.call("read", { file_path: "/root/lines.txt", offset: 2, limit: 2 }));
    // sed -n '2,4p': the toolset returns one line past the limit (adapters.ts remaps it).
    expect(out).toBe("     1\tl2\n     2\tl3\n     3\tl4\n\n\n(exit 0)");
    expect(toOpenCode("read", out, { path: "/root/lines.txt", offset: 2, limit: 2 })).toBe(
      "Read file /root/lines.txt, lines 2-3\n2: l2\n3: l3\n[Output truncated. Continue reading with offset: 4]",
    );
  });

  test("glob and grep come back through the adapters", async () => {
    mkdirSync(join(mount, "mail"), { recursive: true });
    writeFileSync(join(mount, "mail", "a.txt"), "raptor here\n");
    writeFileSync(join(mount, "mail", "b.log"), "raptor too\n");
    const glob = text(await machine.call("glob", { pattern: "*.txt", path: "/root/mail" }));
    expect(glob).toBe("/root/mail/a.txt\n\n\n(exit 0)");
    expect(toOpenCode("glob", glob, { pattern: "*.txt", path: "/root/mail" })).toBe("/root/mail/a.txt");

    const grep = text(await machine.call("grep", { pattern: "raptor", path: "/root/mail" }));
    expect(grep).toContain("/root/mail/a.txt:1:raptor here");
    expect(grep).toContain("/root/mail/b.log:1:raptor too");
    const grepped = text(await machine.call("grep", { pattern: "raptor", path: "/root/mail", include: "*.txt" }));
    expect(grepped).toBe("/root/mail/a.txt:1:raptor here\n\n\n(exit 0)");
    expect(toOpenCode("grep", grepped, { pattern: "raptor", path: "/root/mail" })).toBe(
      "Found 1 matches\n/root/mail/a.txt:\n  Line 1: raptor here\n",
    );
  });

  test("a missing file is the error the adapters expect", async () => {
    const out = text(await machine.call("read", { file_path: "/root/nothing.txt" }));
    expect(out).toContain("Error reading file:");
    expect(toOpenCode("read", out, { path: "/root/nothing.txt" })).toContain("File not found: /root/nothing.txt");
  });

  test("the machine reports itself gone once the container is removed", async () => {
    const other = new DockerSession({ ...opts, container: `${opts.container}-gone` });
    await other.start();
    spawnSync("docker", ["rm", "-f", other.options.container]);
    await expect(other.call("bash", { command: "true" })).rejects.toThrow(/removed/);
  });
});
