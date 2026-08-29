import { cpSync, mkdirSync, rmSync } from "node:fs";
import { resolve } from "node:path";

const output = resolve("out", "AllyControllerDisable");

rmSync(output, { recursive: true, force: true });
mkdirSync(output, { recursive: true });

for (const file of ["main.py", "package.json", "plugin.json"]) {
  cpSync(file, resolve(output, file));
}

cpSync("dist", resolve(output, "dist"), { recursive: true });

console.log(`Plugin ready at ${output}`);
