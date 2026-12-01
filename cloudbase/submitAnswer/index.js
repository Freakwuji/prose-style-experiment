// CloudBase HTTP 云函数：接收文风实验作答，写入 answers 集合。
// 设计约束（与实验协议一致）：
//   · 不存原文、不存 IP、不收集个人信息；只存卷别/版本/选项/耗时/随机 uid。
//   · 幂等：同一 uid 重复提交时覆盖，避免网络重试造成重复样本。
//   · 只做基本形状校验，业务剔除（秒答、控制题错）留给分析脚本。
const tcb = require('@cloudbase/node-sdk');

let wx = null;
try { wx = require('wx-server-sdk'); } catch (e) { wx = null; }

// 两条取库路径：
//  A) wx-server-sdk —— CloudBase/小程序云开发的原生 SDK，靠运行时隐式凭据，无需 secretId
//  B) @cloudbase/node-sdk —— 需要显式 secretId/secretKey（云函数运行时不一定注入）
function pickDb() {
  if (wx) {
    try {
      wx.init({ env: wx.DYNAMIC_CURRENT_ENV });
      return { db: wx.database(), sdk: 'wx-server-sdk' };
    } catch (e) { /* 落到 B */ }
  }
  const envId = process.env.TCB_ENV || process.env.SCF_NAMESPACE || tcb.SYMBOL_CURRENT_ENV;
  const secretId = process.env.TENCENTCLOUD_SECRETID;
  const secretKey = process.env.TENCENTCLOUD_SECRETKEY;
  const sessionToken = process.env.TENCENTCLOUD_SESSIONTOKEN;
  const app = (secretId && secretKey)
    ? tcb.init({ env: envId, secretId, secretKey, sessionToken })
    : tcb.init({ env: envId });
  return { db: app.database(), sdk: 'node-sdk' };
}

const picked = pickDb();
const db = picked.db;
const COL = 'answers';

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'content-type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'Content-Type': 'application/json; charset=utf-8',
};

function rsp(code, obj) {
  return { statusCode: code, headers: CORS, body: JSON.stringify(obj) };
}

// 兼容 CloudBase「HTTP 访问服务」的几种事件形状：
//   1) {httpMethod, body: '{"uid":...}'}          —— API 网关式
//   2) {httpMethod, body: '<base64>', isBase64Encoded:true}
//   3) 直接把 JSON 请求体当事件传进来
//   4) {body: {...}}                              —— body 已被解析成对象
function tryParseString(s, isB64) {
  if (!s) return null;
  if (isB64) {
    try { s = Buffer.from(s, 'base64').toString('utf8'); } catch (e) { /* 继续按明文试 */ }
  }
  try {
    const o = JSON.parse(s);
    if (o && typeof o === 'object') return o;
  } catch (e) { /* 落到 base64 再试一次 */ }
  try {
    const o = JSON.parse(Buffer.from(s, 'base64').toString('utf8'));
    if (o && typeof o === 'object') return o;
  } catch (e) { /* 放弃 */ }
  return null;
}

function parseBody(event) {
  if (!event) return null;
  if (event.uid || event.answers) return event;                 // 形状 3
  for (const key of ['body', 'data']) {
    const raw = event[key];
    if (raw == null) continue;
    if (typeof raw === 'object') {                              // 形状 4
      if (raw.uid || raw.answers) return raw;
      if (typeof raw.body === 'string') {
        const inner = tryParseString(raw.body, raw.isBase64Encoded);
        if (inner) return inner;
      }
      continue;
    }
    const got = tryParseString(String(raw), event.isBase64Encoded);
    if (got && (got.uid || got.answers)) return got;
  }
  return null;
}

exports.main = async (event) => {
  if (event && event.httpMethod === 'OPTIONS') return { statusCode: 204, headers: CORS, body: '' };

  // 诊断分支：只回环境变量名（不含值），用于排查运行时凭据注入情况
  if (event && event.httpMethod === 'GET') {
    const keys = Object.keys(process.env)
      .filter((k) => /SECRET|TOKEN|TCB|SCF|ENV|ROLE|REGION/i.test(k))
      .sort();
    return rsp(200, { ok: true, diag: 'env', keys, node: process.version, sdk: 'node-sdk' });
  }

  const p = parseBody(event);
  if (!p) {
    return rsp(400, {
      ok: false,
      error: 'bad_json',
      sdk: picked.sdk,
      envKeys: Object.keys(process.env).filter((k) => /SECRET|TOKEN|TCB|SCF/i.test(k)).sort(),
      diag: {
        keys: Object.keys(event || {}),
        httpMethod: event && event.httpMethod,
        bodyType: event ? typeof event.body : 'n/a',
        bodyHead: String((event && event.body) || '').slice(0, 160),
      },
    });
  }

  const uid = String(p.uid || '').slice(0, 64);
  const kit = String(p.kit || '').slice(0, 8);
  const version = String(p.version || '').slice(0, 8);
  const answers = Array.isArray(p.answers) ? p.answers.slice(0, 16) : null;
  if (!uid || !answers || answers.length < 1) return rsp(400, { ok: false, error: 'missing_fields' });

  const clean = answers.map((a) => ({
    q: String(a && a.q != null ? a.q : '').slice(0, 16),
    pick: String(a && a.pick ? a.pick : '').slice(0, 4),
    ms: Number(a && a.ms) >= 0 ? Math.round(Number(a.ms)) : null,
  }));

  const doc = {
    uid,
    kit,
    version,
    answers: clean,
    flags: Array.isArray(p.flags) ? p.flags.slice(0, 16).map((f) => String(f).slice(0, 24)) : [],
    totalMs: Number(p.totalMs) >= 0 ? Math.round(Number(p.totalMs)) : null,
    ua: String(p.ua || '').slice(0, 180),
    receivedAt: new Date(),
  };

  // 主通道：云函数日志（不依赖数据库权限，采集时按 "ANS " 前缀过滤）
  console.log('ANS ' + JSON.stringify(doc));

  try {
    // 幂等：先按 uid 查，有就更新，没有就新增
    const hit = await db.collection(COL).where({ uid }).limit(1).get();
    if (hit && hit.data && hit.data.length) {
      await db.collection(COL).doc(hit.data[0]._id).update(doc);
      return rsp(200, { ok: true, mode: 'update', id: hit.data[0]._id });
    }
    const res = await db.collection(COL).add(doc);
    return rsp(200, { ok: true, mode: 'insert', id: res.id });
  } catch (e) {
    const msg = String(e && (e.message || e.errMsg) || e).slice(0, 200);
    // 数据库不可用时的降级通道：作答已在上方写进云函数日志，用日志当接收器。
    // 采集方式：tcb logs search 过滤 ANS 前缀，逐行 JSON 解析。
    return rsp(200, { ok: true, mode: 'log_only', dbError: msg });
  }
};
