#!/usr/bin/env node
/**
 * hooks/scripts/schema-validate.js
 *
 * final_report.json Write 직전 실행되는 PreToolUse 훅.
 * 리포트 스키마 + disclaimer 존재 + severity 유효값 검증.
 */

import { readFileSync } from "fs"

const VALID_SEVERITIES = new Set(["CRITICAL", "HIGH", "MEDIUM", "LOW"])
const VALID_RISK_LEVELS = new Set(["HIGH", "MEDIUM", "LOW", "NONE"])

function main() {
  const fileType = process.argv[3] || "unknown"

  let content
  try {
    content = readFileSync("/dev/stdin", "utf-8")
  } catch {
    process.exit(0)
  }

  let data
  try {
    data = JSON.parse(content)
  } catch {
    console.error("[schema-validate] ❌ JSON 파싱 실패")
    process.exit(1)
  }

  if (fileType !== "final_report") {
    process.exit(0)
  }

  const errors = []

  // 필수 필드
  const required = ["session_id", "generated_at", "overall_risk_level", "executive_summary", "findings", "disclaimer"]
  for (const f of required) {
    if (!data[f] && data[f] !== 0) errors.push(`${f} 누락`)
  }

  // overall_risk_level 유효값
  if (data.overall_risk_level && !VALID_RISK_LEVELS.has(data.overall_risk_level)) {
    errors.push(`overall_risk_level 유효하지 않음: ${data.overall_risk_level}`)
  }

  // disclaimer 필수
  if (!data.disclaimer?.trim()) {
    errors.push("disclaimer 비어있음 — 필수")
  }

  // findings 검증
  const ranks = []
  for (const f of data.findings || []) {
    if (!VALID_SEVERITIES.has(f.severity)) {
      errors.push(`finding ${f.vuln_id}: severity 유효하지 않음 (${f.severity})`)
    }
    if (!f.plain_language_explanation?.trim()) {
      errors.push(`finding ${f.vuln_id}: plain_language_explanation 비어있음`)
    }
    if (f.rank) ranks.push(f.rank)
  }

  // 순위 연속성
  const sortedRanks = [...ranks].sort((a, b) => a - b)
  const expectedRanks = Array.from({ length: ranks.length }, (_, i) => i + 1)
  if (JSON.stringify(sortedRanks) !== JSON.stringify(expectedRanks)) {
    errors.push(`findings 순위 불연속: ${sortedRanks.join(",")}`)
  }

  if (errors.length > 0) {
    console.error("[schema-validate] ❌ 스키마 오류 — final_report.json 저장 차단:")
    errors.forEach(e => console.error(`  - ${e}`))
    process.exit(1)
  }

  console.log(`[schema-validate] ✓ final_report 검증 통과 (risk=${data.overall_risk_level} findings=${data.findings?.length})`)
  process.exit(0)
}

main()
