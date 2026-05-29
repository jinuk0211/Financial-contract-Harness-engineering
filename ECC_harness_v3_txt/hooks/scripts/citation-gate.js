#!/usr/bin/env node
/**
 * hooks/scripts/citation-gate.js
 *
 * validated_findings.json Write 직전 실행되는 PreToolUse 훅.
 * LLM이 생성한 법령 인용이 statutes_db.json에 존재하는지 검증.
 * 검증 실패 시 Write를 차단하고 에러를 반환한다.
 *
 * 사용: node hooks/scripts/citation-gate.js <file_path>
 */

import { readFileSync, existsSync } from "fs"
import { resolve } from "path"

const STATUTES_DB_PATH = resolve("data/statutes_db.json")
const PRECEDENTS_PATH = resolve("data/precedents.json")

// ── 법령 DB 로드 ────────────────────────────────────────────
function loadStatutesDb() {
  if (!existsSync(STATUTES_DB_PATH)) {
    // 내장 핵심 법령 목록 (fallback)
    return {
      "보험업법": ["제95조", "제95조의2", "제95조의3", "제102조", "제102조의3", "제127조"],
      "상법": ["제638조", "제638조의2", "제651조", "제651조의2", "제659조", "제660조", "제663조"],
      "약관의 규제에 관한 법률": ["제6조", "제7조", "제8조", "제9조", "제10조", "제11조"],
      "금융소비자보호법": ["제17조", "제18조", "제19조", "제20조", "제21조", "제46조", "제47조"],
      "민법": ["제103조", "제388조", "제356조", "제428조"],
      "은행법": ["제52조", "제52조의2"],
      "이자제한법": ["제2조"],
      "개인정보보호법": ["제15조", "제17조", "제18조", "제22조"],
      "신용정보법": ["제33조", "제34조"],
    }
  }
  return JSON.parse(readFileSync(STATUTES_DB_PATH, "utf-8"))
}

function loadPrecedents() {
  if (!existsSync(PRECEDENTS_PATH)) return []
  return JSON.parse(readFileSync(PRECEDENTS_PATH, "utf-8"))
}

// ── 정규화 ──────────────────────────────────────────────────
function normalizeLawName(name) {
  return name.replace(/\s+/g, "").toLowerCase()
}

function normalizeArticle(article) {
  return article.replace(/\s+/g, "")
}

function normalizeCaseNumber(cn) {
  return cn.replace(/\s+/g, "")
}

// ── 검증 함수 ────────────────────────────────────────────────
function verifyStatute(lawName, article, db) {
  const normLaw = normalizeLawName(lawName)
  const normArt = normalizeArticle(article)

  for (const [dbLaw, articles] of Object.entries(db)) {
    if (normalizeLawName(dbLaw) === normLaw) {
      if (articles.map(normalizeArticle).includes(normArt)) {
        return { verified: true }
      }
      return { verified: false, reason: `${lawName}에 ${article} 없음` }
    }
  }
  return { verified: false, reason: `알 수 없는 법령: ${lawName}` }
}

function verifyPrecedent(caseNumber, precedents) {
  const normQuery = normalizeCaseNumber(caseNumber)
  const found = precedents.find(
    (p) => normalizeCaseNumber(p.case_number) === normQuery
  )
  if (found) return { verified: true }
  return { verified: false, reason: `판례 DB 미확인: ${caseNumber}` }
}

// ── 메인 ────────────────────────────────────────────────────
function main() {
  const filePath = process.argv[2]
  if (!filePath) {
    console.error("[citation-gate] 파일 경로 미입력")
    process.exit(1)
  }

  // 쓰려는 JSON 읽기 (stdin 또는 파일)
  let content
  try {
    content = readFileSync("/dev/stdin", "utf-8")
  } catch {
    try {
      content = readFileSync(filePath, "utf-8")
    } catch {
      // 파일이 아직 없으면 (새로 쓰는 경우) 통과
      process.exit(0)
    }
  }

  let data
  try {
    data = JSON.parse(content)
  } catch {
    console.error("[citation-gate] JSON 파싱 실패")
    process.exit(1)
  }

  const statutesDb = loadStatutesDb()
  const precedents = loadPrecedents()

  const findings = data.findings || []
  const blocked = []
  let hallucination_count = 0

  for (const finding of findings) {
    const lg = finding.legal_grounds || {}

    // 법령 검증
    for (const statute of lg.statutes || []) {
      if (!statute.verified) {
        const result = verifyStatute(statute.law_name, statute.article, statutesDb)
        if (!result.verified) {
          hallucination_count++
          blocked.push({
            type: "statute",
            vuln_id: finding.vuln_id,
            law: `${statute.law_name} ${statute.article}`,
            reason: result.reason,
          })
        }
      }
    }

    // 판례 검증
    for (const p of lg.precedents || []) {
      const result = verifyPrecedent(p.case_number, precedents)
      if (!result.verified) {
        hallucination_count++
        blocked.push({
          type: "precedent",
          vuln_id: finding.vuln_id,
          case_number: p.case_number,
          reason: result.reason,
        })
      }
    }
  }

  if (blocked.length > 0) {
    console.error(
      `[citation-gate] ❌ CITATION_HALLUCINATION 차단 ${blocked.length}건:`
    )
    for (const b of blocked) {
      if (b.type === "statute") {
        console.error(`  법령: ${b.law} (${b.reason})`)
      } else {
        console.error(`  판례: ${b.case_number} (${b.reason})`)
      }
    }
    console.error(
      "[citation-gate] validated_findings.json 저장 차단. 검증된 인용만 포함하세요."
    )
    process.exit(1)  // Write 차단
  }

  console.log(
    `[citation-gate] ✓ 인용 검증 통과 (법령+판례 ${findings.reduce((s, f) => s + (f.legal_grounds?.statutes?.length || 0) + (f.legal_grounds?.precedents?.length || 0), 0)}건)`
  )
  process.exit(0)
}

main()
