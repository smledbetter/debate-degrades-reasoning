// Takes Argdown text from stdin, outputs JSON to stdout
// { valid: bool, claims: int, arguments: int, supports: int, attacks: int, errors: string[] }

const { ArgdownApplication, ParserPlugin, ModelPlugin } = require("@argdown/core");

const input = require("fs").readFileSync("/dev/stdin", "utf8");

const app = new ArgdownApplication();
app.addPlugin(new ParserPlugin(), "parse");
app.addPlugin(new ModelPlugin(), "build-model");

try {
  const result = app.run({
    process: ["parse", "build-model"],
    input: input,
  });

  const claims = result.statements ? Object.keys(result.statements).length : 0;
  const args = result.arguments ? Object.keys(result.arguments).length : 0;
  const relations = result.relations || [];
  const supports = relations.filter(r => r.relationType === "support" || r.relationType === "entails").length;
  const attacks = relations.filter(r => r.relationType === "attack" || r.relationType === "contrary" || r.relationType === "contradiction").length;
  const errors = result.parserErrors || [];

  console.log(JSON.stringify({
    valid: errors.length === 0 && (claims > 0 || args > 0),
    claims: claims,
    arguments: args,
    supports: supports,
    attacks: attacks,
    errors: errors.map(e => e.message || String(e))
  }));
} catch (e) {
  console.log(JSON.stringify({
    valid: false,
    claims: 0,
    arguments: 0,
    supports: 0,
    attacks: 0,
    errors: [String(e)]
  }));
}
