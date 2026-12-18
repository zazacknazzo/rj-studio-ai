import { test } from "node:test";
import assert from "node:assert/strict";
import { change, example, queue, nextAction } from "../../preview/livia/model.js";

test("assumir e resolver não liberam a IA nem alteram o histórico", () => {
  const [first, ...others] = example();
  assert.equal(queue(others).length, 2);
  assert.equal(change(first, "release"), first);
  assert.equal(change(first, "resolve"), first);
  const taken = change(first, "take");
  assert.equal(taken.control, "human");
  assert.equal(change(taken, "release"), taken);
  const resolved = change(taken, "resolve");
  assert.equal(resolved.control, "human");
  assert.equal(queue([resolved, ...others]).length, 2);
  assert.equal(change(resolved, "resolve"), resolved);
  const returned = change(resolved, "release");
  assert.equal(returned.control, "auto");
  assert.equal(returned.messages, first.messages);
  assert.equal(change(returned, "release"), returned);
});

test("assumir conversa automática não inventa pendência", () => {
  const chats = example();
  const taken = change(chats.at(-1), "take");
  assert.equal(taken.control, "human");
  assert.equal(nextAction(taken), "release");
  assert.equal(queue([taken]).length, 0);
  assert.deepEqual(
    queue(chats.reverse()).map((c) => c.id),
    ["ana", "bruno", "clara"],
  );
});
