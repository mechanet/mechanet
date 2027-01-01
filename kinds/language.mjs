import { rows } from "./rows.mjs"; import { compile } from "../agent/lang.mjs";
/// the fast language: a part of JavaScript, compiled the same way everywhere
export default rows({ name: "language", id: 1, py: false, steps: 2e8, width: j => compile(j.source).inputs, start: async () => .45, /* §204: steps in a second, see agent/steps_test.mjs */ pace: 2.2e8, zero: .45 });
