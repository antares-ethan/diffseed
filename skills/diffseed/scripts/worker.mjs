// Local trusted pure functions only. This child process is not a security sandbox.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const [file, name] = process.argv.slice(2);
const send = process.stdout.write.bind(process.stdout);
console.log = console.info = console.debug = () => {};
const invalid = value => {
  if (['string', 'boolean'].includes(typeof value) || value === null) return false;
  if (typeof value === 'number') return !Number.isFinite(value) ||
    (Number.isInteger(value) && !Number.isSafeInteger(value));
  if (Array.isArray(value)) return value.length !== Object.keys(value).length || value.some(invalid);
  if (typeof value !== 'object' || ![Object.prototype, null].includes(Object.getPrototypeOf(value))) return true;
  return Object.values(value).some(invalid) || Object.getOwnPropertySymbols(value).length > 0;
};
const inputs = JSON.parse(readFileSync(0, 'utf8'));
const module = await import(pathToFileURL(file).href);
const fn = module[name] ?? module.default?.[name];
if (typeof fn !== 'function') throw new Error('Missing named function ' + name);
const output = [];
for (const input of inputs) {
  let value;
  try {
    value = await fn(input);
  } catch (error) {
    output.push({error: String(error?.name || 'Thrown').slice(0, 100)});
    continue;
  }
  try {
    if (invalid(value)) throw new Error();
    const encoded = JSON.stringify(value);
    if (Buffer.byteLength(encoded) > 32768) throw new Error();
    output.push({value: JSON.parse(encoded)});
  } catch {
    output.push({unsupported:true});
  }
}
send(JSON.stringify(output));
