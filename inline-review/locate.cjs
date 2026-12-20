// Parse text from GitHub as syntax only. Never load the project, its config or its imports.
'use strict'
const fs = require('node:fs')
const ts = require(process.argv[2])
const input = JSON.parse(fs.readFileSync(0, 'utf8'))
const hits = []

function unwrap(n) {
  while (n && (ts.isParenthesizedExpression(n) || ts.isAsExpression(n) ||
               ts.isSatisfiesExpression(n) || ts.isNonNullExpression(n))) n = n.expression
  return n
}

function key(n) {
  if (n && (ts.isIdentifier(n) || ts.isStringLiteral(n))) return n.text
}

function literal(n) {
  if (n && ts.isStringLiteralLike(n)) return n.text
}

// A try body can use an outer binding. Never cross a function or a branch.
function preceding(statement) {
  const block = statement.parent
  if (!block.statements) return []
  const before = block.statements.slice(0, block.statements.indexOf(statement))
  const outer = block.parent
  return outer && ts.isTryStatement(outer) && outer.tryBlock === block
    ? preceding(outer).concat(before) : before
}

function mentions(node, name) {
  return (ts.isIdentifier(node) && node.text === name) ||
    ts.forEachChild(node, child => mentions(child, name))
}

function local(expr, statement, depth = 0) {
  const n = unwrap(expr)
  if (!n || !ts.isIdentifier(n) || depth > 4) return [n, statement]
  for (const s of preceding(statement).reverse()) {
    if (!ts.isVariableStatement(s)) continue
    for (const decl of s.declarationList.declarations) {
      if (ts.isIdentifier(decl.name) && decl.name.text === n.text) {
        if (!(s.declarationList.flags & ts.NodeFlags.Const)) return []
        return local(decl.initializer, s, depth + 1)
      }
      if (mentions(decl.name, n.text)) return []
    }
  }
  return []
}

function property(obj, name) {
  if (!obj || !ts.isObjectLiteralExpression(obj) ||
      obj.properties.some(p => !ts.isPropertyAssignment(p) || !key(p.name))) return
  const props = obj.properties.filter(p => key(p.name) === name)
  if (props.length === 1) return props[0].initializer
}

function assignedKey(expr, object) {
  if (!ts.isBinaryExpression(expr) || expr.operatorToken.kind !== ts.SyntaxKind.EqualsToken) return
  const lhs = expr.left
  if (!(ts.isPropertyAccessExpression(lhs) || ts.isElementAccessExpression(lhs)) ||
      !ts.isIdentifier(lhs.expression) || lhs.expression.text !== object) return
  return ts.isPropertyAccessExpression(lhs) ? key(lhs.name) : literal(lhs.argumentExpression)
}

function plain(n) {
  // Keep the delete suggestion narrow even when attribution itself is clear.
  if (!n) return false
  if (ts.isIdentifier(n) || ts.isLiteralExpression(n) ||
      [ts.SyntaxKind.TrueKeyword, ts.SyntaxKind.FalseKeyword, ts.SyntaxKind.NullKeyword].includes(n.kind)) return true
  if (ts.isPropertyAccessExpression(n)) return plain(n.expression)
  return ts.isCallExpression(n) && ['document.querySelector', 'document.getElementById'].includes(n.expression.getText()) &&
    n.arguments.length === 1 && literal(n.arguments[0]) !== undefined
}

function inspect(unit) {
  const file = ts.createSourceFile('source.' + unit.ext, unit.text, ts.ScriptTarget.Latest, true)
  if (file.parseDiagnostics.length) throw Error('Invalid syntax')
  const lines = unit.text.split('\n')

  function record(node, field, value) {
    const start = file.getLineAndCharacterOfPosition(node.getStart())
    const end = file.getLineAndCharacterOfPosition(node.end)
    const line = unit.offset + start.line + 1
    const text = lines[start.line].trim()
    const ownLine = start.line === end.line && (text === node.getText() || text === node.getText() + ',')
    const deletable = ownLine && plain(value) && !(unit.embedded && (start.line === 0 || end.line === lines.length - 1))
    hits.push({index: unit.index, field, line, deletable})
  }

  function payload(expr, statement) {
    const [obj, decl] = local(expr, statement)
    if (!obj || !ts.isObjectLiteralExpression(obj)) return
    const fields = new Map()
    function add(name, node, value) {
      if (!name || fields.has(name)) return false
      fields.set(name, {node, value})
      return true
    }
    for (const p of obj.properties) {
      if (ts.isPropertyAssignment(p)) {
        if (!add(key(p.name), p, p.initializer)) return
      } else if (ts.isShorthandPropertyAssignment(p)) {
        if (!add(key(p.name), p, p.name)) return
      } else return
    }
    const name = unwrap(expr)
    if (name && ts.isIdentifier(name) && decl !== statement) {
      // Allow simple top-level field assignments between declaration and serialization.
      const list = preceding(statement)
      if (!list.includes(decl)) return
      const binding = decl.declarationList.declarations
      if (binding.length !== 1 || key(binding[0].name) !== name.text) return
      for (const s of list.slice(list.indexOf(decl) + 1)) {
        if (!mentions(s, name.text)) continue
        if (!ts.isExpressionStatement(s) || !ts.isBinaryExpression(s.expression)) return
        if (!add(assignedKey(s.expression, name.text), s, s.expression.right)) return
      }
    }
    if (!input.required.every(k => fields.has(k))) return
    for (const field of input.fields) {
      const hit = fields.get(field)
      if (hit) record(hit.node, field, hit.value)
    }
  }

  function request(call) {
    const callee = call.expression.getText()
    const statement = ts.findAncestor(call, n => ts.isStatement(n) || ts.isFunctionLike(n))
    if (!statement || !ts.isStatement(statement) || !statement.parent.statements) return
    const [url, arg] = call.arguments
    const endpoint = literal(local(url, statement)[0])
    if (endpoint !== input.endpoint) return
    if (callee === 'axios.' + input.method.toLowerCase()) return payload(arg, statement)
    if (callee !== 'fetch' && callee !== 'window.fetch' && callee !== 'globalThis.fetch') return
    if (!arg || !ts.isObjectLiteralExpression(unwrap(arg))) return
    const [options, at] = local(arg, statement)
    const method = literal(local(property(options, 'method'), at)[0])
    if (method?.toUpperCase() !== input.method) return
    const [body, where] = local(property(options, 'body'), at)
    if (!body || !ts.isCallExpression(body) || body.expression.getText() !== 'JSON.stringify' ||
        body.arguments.length !== 1) return
    payload(body.arguments[0], where)
  }

  function walk(node) {
    if (ts.isCallExpression(node)) request(node)
    ts.forEachChild(node, walk)
  }
  walk(file)
}
for (const unit of input.units) inspect(unit)
process.stdout.write(JSON.stringify(hits))
