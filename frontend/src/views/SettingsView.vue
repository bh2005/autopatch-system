<template>
  <div>
    <div class="flex items-center justify-between mb-5">
      <h1 class="text-xl font-bold text-gray-900 dark:text-white">Einstellungen</h1>
      <transition name="fade">
        <span v-if="saved" class="text-sm text-green-600 dark:text-green-400 font-medium">✓ Gespeichert</span>
      </transition>
    </div>

    <!-- Tab-Leiste -->
    <div class="flex gap-1 mb-5 bg-gray-100 dark:bg-slate-800/60 p-1 rounded-xl w-fit flex-wrap">
      <button
        v-for="t in tabs" :key="t.id"
        @click="activeTab = t.id"
        class="px-3.5 py-1.5 rounded-lg text-sm font-medium transition-colors"
        :class="activeTab === t.id
          ? 'bg-white dark:bg-slate-700 text-gray-800 dark:text-slate-100 shadow-sm'
          : 'text-gray-500 dark:text-slate-400 hover:text-gray-700 dark:hover:text-slate-200'"
      >{{ t.label }}</button>
    </div>

    <!-- ── SSH-Key ──────────────────────────────────────────────────── -->
    <div v-show="activeTab === 'ssh'" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden max-w-2xl">
      <div class="px-4 py-3 border-b border-gray-100 dark:border-slate-700">
        <h2 class="text-sm font-semibold text-gray-800 dark:text-slate-100">SSH-Key</h2>
      </div>
      <div class="p-4 space-y-4">
          <div v-if="key.loading" class="text-gray-400 dark:text-slate-500 text-sm">Laden…</div>
          <template v-else>
            <!-- Status -->
            <div class="flex items-center gap-3">
              <span class="inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium"
                :class="key.info.exists
                  ? 'bg-green-100 text-green-700 dark:bg-green-900/50 dark:text-green-300'
                  : 'bg-gray-100 text-gray-500 dark:bg-slate-700 dark:text-slate-400'">
                {{ key.info.exists ? 'Key vorhanden' : 'Kein Key' }}
              </span>
              <span class="text-xs text-gray-400 dark:text-slate-500 font-mono truncate">{{ key.info.path }}</span>
            </div>

            <!-- Fingerprint -->
            <div v-if="key.info.fingerprint"
              class="text-xs text-gray-500 dark:text-slate-400 font-mono break-all bg-gray-50 dark:bg-slate-900/50 border border-gray-200 dark:border-slate-700 p-2 rounded-lg">
              {{ key.info.fingerprint }}
            </div>

            <!-- Generieren -->
            <div class="bg-gray-50 dark:bg-slate-900/40 border border-gray-200 dark:border-slate-700 rounded-lg p-3 space-y-2">
              <label class="label">SSH-Key generieren</label>
              <div class="flex items-center gap-2 flex-wrap">
                <select v-model="key.genType" class="input w-32 text-sm">
                  <option value="ed25519">ed25519</option>
                  <option value="rsa">RSA 4096</option>
                </select>
                <button class="btn-primary text-sm" :disabled="key.generating" @click="generateKey">
                  {{ key.generating ? 'Generiere…' : 'Generieren' }}
                </button>
                <button v-if="key.info.exists" class="btn-ghost text-sm" @click="sshkeysApi.downloadPublicKey()" title="Public Key herunterladen">
                  ↓ Public Key
                </button>
              </div>
              <p class="text-xs text-gray-400 dark:text-slate-500">Ein neuer Key überschreibt den bestehenden.</p>
            </div>

            <!-- Upload -->
            <div class="space-y-2">
              <label class="label">Private Key hochladen (.pem / id_rsa)</label>
              <input type="file" @change="onFileChange" class="text-sm text-gray-600 dark:text-slate-300" accept=".pem,.key,*" />
              <button v-if="key.file" class="btn-primary text-sm" :disabled="key.uploading" @click="uploadKey">
                {{ key.uploading ? 'Hochladen…' : 'Key hochladen' }}
              </button>
            </div>

            <!-- Public Key -->
            <div v-if="key.info.public_key" class="space-y-1">
              <label class="label">Public Key</label>
              <textarea
                readonly
                class="input font-mono text-xs resize-none h-20 bg-gray-50 dark:bg-slate-900/50 cursor-pointer"
                :value="key.info.public_key"
                @click="copyPubKey"
              />
              <p class="text-xs text-gray-400 dark:text-slate-500">Klicken zum Kopieren → in <code class="bg-gray-100 dark:bg-slate-700 px-1 rounded">authorized_keys</code> der Ziel-Server eintragen</p>
            </div>

            <!-- Verbindungstest -->
            <div class="space-y-2">
              <label class="label">Verbindungstest</label>
              <div class="max-h-32 overflow-y-auto space-y-0.5 border border-gray-200 dark:border-slate-700 rounded-lg p-2 bg-gray-50 dark:bg-slate-900/40">
                <label
                  v-for="h in hosts" :key="h.id"
                  class="flex items-center gap-2 text-sm cursor-pointer hover:bg-gray-100 dark:hover:bg-slate-700/50 px-2 py-0.5 rounded"
                >
                  <input type="checkbox" :value="h.id" v-model="key.testSelected" class="accent-ks-600" />
                  <span class="text-gray-700 dark:text-slate-200">{{ h.hostname }}</span>
                  <span class="text-gray-400 dark:text-slate-500 text-xs ml-auto">{{ h.ip }}</span>
                </label>
                <div v-if="!hosts.length" class="text-xs text-gray-400 dark:text-slate-500 px-2 py-1">Keine Hosts konfiguriert.</div>
              </div>
              <button class="btn-ghost text-sm" :disabled="!key.testSelected.length || key.testing" @click="testConn">
                {{ key.testing ? 'Teste…' : 'ansible -m ping' }}
              </button>
              <pre v-if="key.testOutput"
                class="mt-1 bg-slate-900 rounded-lg p-3 text-xs text-green-400 max-h-36 overflow-y-auto">{{ key.testOutput }}</pre>
            </div>

            <!-- Key auf Host einspielen -->
            <div class="bg-gray-50 dark:bg-slate-900/40 border border-gray-200 dark:border-slate-700 rounded-lg p-3 space-y-2">
              <label class="label">Key auf Host einspielen</label>
              <p class="text-xs text-gray-400 dark:text-slate-500">
                Einmalig per SSH-Passwort verbinden und Public Key in
                <code class="bg-gray-100 dark:bg-slate-700 px-1 rounded">~/.ssh/authorized_keys</code>
                eintragen.
              </p>
              <select v-model="deploy.hostId" class="input text-sm w-full">
                <option :value="null" disabled>Host auswählen…</option>
                <option v-for="h in hosts" :key="h.id" :value="h.id">{{ h.hostname }} ({{ h.ip }})</option>
              </select>
              <div class="flex gap-2">
                <input v-model="deploy.tempUser"     class="input text-sm flex-1" placeholder="SSH-Benutzer" />
                <input v-model="deploy.tempPassword" class="input text-sm flex-1" type="password"
                       placeholder="SSH-Passwort" @keyup.enter="deployKey" />
              </div>
              <button
                class="btn-primary text-sm"
                :disabled="!deploy.hostId || !deploy.tempUser || !deploy.tempPassword || deploy.deploying"
                @click="deployKey"
              >
                {{ deploy.deploying ? 'Einspielen…' : 'Key einspielen' }}
              </button>
              <div v-if="deploy.msg" class="text-sm"
                   :class="deploy.msgOk ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'">
                {{ deploy.msg }}
              </div>
            </div>

            <!-- Löschen -->
            <button v-if="key.info.exists" class="btn-danger text-sm" @click="deleteKey">Key löschen</button>

            <!-- Nachricht -->
            <div v-if="key.msg" class="text-sm" :class="key.msgOk ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'">
              {{ key.msg }}
            </div>
          </template>
        </div>
      </div>

    <!-- ── Ansible ──────────────────────────────────────────────────── -->
      <div v-show="activeTab === 'ansible'" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden max-w-2xl">
        <div class="px-4 py-3 border-b border-gray-100 dark:border-slate-700">
          <h2 class="text-sm font-semibold text-gray-800 dark:text-slate-100">Ansible</h2>
        </div>
        <div class="p-4 space-y-3">
          <div v-for="k in ansibleKeys" :key="k">
            <label class="label">{{ k }}</label>
            <div class="flex gap-2">
              <input v-model="edits[k]" class="input text-sm" />
              <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits[k] === settings[k]" @click="save(k)">
                Speichern
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- ── Proxy ─────────────────────────────────────────────────── -->
      <div v-show="activeTab === 'proxy'" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden max-w-2xl">
        <div class="px-4 py-3 border-b border-gray-100 dark:border-slate-700 flex items-center gap-4">
          <h2 class="text-sm font-semibold text-gray-800 dark:text-slate-100">HTTP-Proxy</h2>
          <button
            class="relative inline-flex h-5 w-9 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors"
            :class="edits.proxy_enabled === 'true' ? 'bg-ks-500' : 'bg-gray-300 dark:bg-slate-600'"
            @click="toggleProxy"
            role="switch"
            :aria-checked="edits.proxy_enabled === 'true'"
          >
            <span
              class="pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow ring-0 transition-transform"
              :class="edits.proxy_enabled === 'true' ? 'translate-x-4' : 'translate-x-0'"
            />
          </button>
          <span class="text-xs text-gray-400 dark:text-slate-500">
            {{ edits.proxy_enabled === 'true' ? 'aktiviert' : 'deaktiviert' }}
          </span>
        </div>
        <div class="p-4 space-y-3">
          <p class="text-xs text-gray-400 dark:text-slate-500">
            Wird als <code class="bg-gray-100 dark:bg-slate-700 px-1 rounded">proxy_env</code> an alle Ansible-Playbooks übergeben.
            Wirkt auf <code class="bg-gray-100 dark:bg-slate-700 px-1 rounded">apt update</code> und <code class="bg-gray-100 dark:bg-slate-700 px-1 rounded">apt upgrade</code>.
          </p>
          <div>
            <label class="label">HTTP-Proxy (proxy_http)</label>
            <div class="flex gap-2">
              <input v-model="edits.proxy_http" class="input text-sm" placeholder="http://proxy.example.com:8080" :disabled="edits.proxy_enabled !== 'true'" />
              <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits.proxy_http === settings.proxy_http" @click="save('proxy_http')">Speichern</button>
            </div>
          </div>
          <div>
            <label class="label">HTTPS-Proxy (proxy_https)</label>
            <div class="flex gap-2">
              <input v-model="edits.proxy_https" class="input text-sm" placeholder="http://proxy.example.com:8080" :disabled="edits.proxy_enabled !== 'true'" />
              <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits.proxy_https === settings.proxy_https" @click="save('proxy_https')">Speichern</button>
            </div>
          </div>
          <div>
            <label class="label">Kein Proxy für (proxy_no_proxy)</label>
            <div class="flex gap-2">
              <input v-model="edits.proxy_no_proxy" class="input text-sm" placeholder="localhost,127.0.0.1,10.0.0.0/8" :disabled="edits.proxy_enabled !== 'true'" />
              <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits.proxy_no_proxy === settings.proxy_no_proxy" @click="save('proxy_no_proxy')">Speichern</button>
            </div>
          </div>
          <div class="flex items-center gap-3 pt-1">
            <button
              class="btn-ghost text-sm"
              :disabled="proxy.testing || (!edits.proxy_http && !edits.proxy_https)"
              @click="testProxy"
            >
              {{ proxy.testing ? 'Teste…' : '⚡ Verbindung testen' }}
            </button>
            <span v-if="proxy.result !== null" class="text-xs font-medium"
              :class="proxy.result.ok ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'">
              {{ proxy.result.ok
                ? `● Erreichbar (${proxy.result.ms} ms) → ${proxy.result.url}`
                : `✗ Fehler: ${proxy.result.error}` }}
            </span>
          </div>
        </div>
      </div>

      <!-- ── CVE Alerting ─────────────────────────────────────────── -->
      <div v-show="activeTab === 'alerting'" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden max-w-2xl">
        <div class="px-4 py-3 border-b border-gray-100 dark:border-slate-700 flex items-center gap-4">
          <h2 class="text-sm font-semibold text-gray-800 dark:text-slate-100">CVE-Alerting</h2>
          <button
            class="relative inline-flex h-5 w-9 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors"
            :class="edits.cve_alert_enabled === 'true' ? 'bg-ks-500' : 'bg-gray-300 dark:bg-slate-600'"
            @click="toggleCveAlert"
            role="switch"
          >
            <span class="pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow ring-0 transition-transform"
              :class="edits.cve_alert_enabled === 'true' ? 'translate-x-4' : 'translate-x-0'" />
          </button>
          <span class="text-xs text-gray-400 dark:text-slate-500">{{ edits.cve_alert_enabled === 'true' ? 'aktiviert' : 'deaktiviert' }}</span>
        </div>
        <div class="p-4 space-y-3">
          <p class="text-xs text-gray-400 dark:text-slate-500">
            Sendet automatisch eine Notification (E-Mail / Webhook) wenn ein CVE-Check Findings
            über der gewählten Schwelle findet. Täglich automatischer Check aller Hosts.
          </p>
          <div>
            <label class="label">Mindest-Schweregrad für Alert</label>
            <div class="flex gap-2">
              <select v-model="edits.cve_alert_severity" class="input text-sm w-40">
                <option value="CRITICAL">Nur CRITICAL</option>
                <option value="HIGH">HIGH + CRITICAL</option>
              </select>
              <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits.cve_alert_severity === settings.cve_alert_severity" @click="save('cve_alert_severity')">Speichern</button>
            </div>
          </div>
          <p class="text-xs text-gray-400 dark:text-slate-500">
            Notifications müssen unter <strong>E-Mail / Webhook</strong> konfiguriert sein.
            Einträge mit „Bei Fehler" oder „Immer" erhalten CVE-Alerts.
          </p>
        </div>
      </div>

      <!-- ── SMTP ────────────────────────────────────────────────────── -->
      <div v-show="activeTab === 'smtp'" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden max-w-2xl">
        <div class="px-4 py-3 border-b border-gray-100 dark:border-slate-700">
          <h2 class="text-sm font-semibold text-gray-800 dark:text-slate-100">SMTP (E-Mail)</h2>
        </div>
        <div class="p-4 space-y-3">
          <div v-for="k in smtpKeys" :key="k">
            <label class="label">{{ k }}</label>
            <div class="flex gap-2">
              <input
                v-model="edits[k]"
                class="input text-sm"
                :type="k === 'smtp_password' ? 'password' : 'text'"
              />
              <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits[k] === settings[k]" @click="save(k)">
                Speichern
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- ── RSyslog ───────────────────────────────────────────────── -->
      <div v-show="activeTab === 'logging'" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden max-w-3xl">
        <div class="px-4 py-3 border-b border-gray-100 dark:border-slate-700">
          <h2 class="text-sm font-semibold text-gray-800 dark:text-slate-100">RSyslog / Log-Weiterleitung</h2>
        </div>
        <div class="p-4">
          <p class="text-xs text-gray-400 dark:text-slate-500 mb-4">
            Alle strukturierten Logs werden zusätzlich an diesen Syslog-Server weitergeleitet (JSON-Format).
            Leeres Host-Feld = Weiterleitung deaktiviert. Änderungen wirken sofort ohne Neustart.
          </p>
          <div class="grid grid-cols-1 lg:grid-cols-3 gap-3">
            <div>
              <label class="label">Host / IP (rsyslog_host)</label>
              <div class="flex gap-2">
                <input v-model="edits.rsyslog_host" class="input text-sm" placeholder="syslog.example.com" />
                <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits.rsyslog_host === settings.rsyslog_host" @click="save('rsyslog_host')">
                  Speichern
                </button>
              </div>
            </div>
            <div>
              <label class="label">Port (rsyslog_port)</label>
              <div class="flex gap-2">
                <input v-model="edits.rsyslog_port" class="input text-sm" type="number" min="1" max="65535" placeholder="514" />
                <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits.rsyslog_port === settings.rsyslog_port" @click="save('rsyslog_port')">
                  Speichern
                </button>
              </div>
            </div>
            <div>
              <label class="label">Protokoll (rsyslog_protocol)</label>
              <div class="flex gap-2">
                <select v-model="edits.rsyslog_protocol" class="input text-sm">
                  <option value="udp">UDP (Standard)</option>
                  <option value="tcp">TCP (zuverlässig)</option>
                </select>
                <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits.rsyslog_protocol === settings.rsyslog_protocol" @click="save('rsyslog_protocol')">
                  Speichern
                </button>
              </div>
            </div>
          </div>
          <div v-if="edits.rsyslog_host" class="mt-3 flex items-center gap-2 text-xs text-green-600 dark:text-green-400">
            <span>●</span>
            <span>Weiterleitung aktiv →
              <code class="bg-gray-100 dark:bg-slate-700 px-1 rounded">
                {{ edits.rsyslog_host }}:{{ edits.rsyslog_port || 514 }} ({{ edits.rsyslog_protocol || 'udp' }})
              </code>
            </span>
          </div>
          <div v-else class="mt-3 text-xs text-gray-400 dark:text-slate-500">
            ○ Keine Weiterleitung konfiguriert — Host-Feld ausfüllen und speichern.
          </div>
        </div>
      </div>

      <!-- ── LDAP / AD ───────────────────────────────────────────────── -->
      <div v-show="activeTab === 'ldap'" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden max-w-3xl">
        <div class="px-4 py-3 border-b border-gray-100 dark:border-slate-700 flex items-center gap-4">
          <h2 class="text-sm font-semibold text-gray-800 dark:text-slate-100">LDAP / Active Directory</h2>
          <!-- Toggle -->
          <button
            class="relative inline-flex h-5 w-9 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors"
            :class="edits.ldap_enabled === 'true' ? 'bg-ks-500' : 'bg-gray-300 dark:bg-slate-600'"
            @click="toggleLdap"
            role="switch"
            :aria-checked="edits.ldap_enabled === 'true'"
          >
            <span
              class="pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow ring-0 transition-transform"
              :class="edits.ldap_enabled === 'true' ? 'translate-x-4' : 'translate-x-0'"
            />
          </button>
          <span class="text-xs text-gray-400 dark:text-slate-500">{{ edits.ldap_enabled === 'true' ? 'aktiviert' : 'deaktiviert' }}</span>
        </div>
        <div class="p-4">
          <p class="text-xs text-gray-400 dark:text-slate-500 mb-4">
            Bind-Passwort nicht hier — bitte
            <code class="bg-gray-100 dark:bg-slate-700 px-1 rounded">LDAP_BIND_PASSWORD</code>
            in der <code class="bg-gray-100 dark:bg-slate-700 px-1 rounded">.env</code> setzen.
          </p>
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
            <div v-for="k in ldapTextKeys" :key="k">
              <label class="label">{{ ldapLabels[k] }}</label>
              <div class="flex gap-2">
                <input v-model="edits[k]" class="input text-sm" :placeholder="ldapPlaceholders[k] ?? ''" />
                <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits[k] === settings[k]" @click="save(k)">
                  Speichern
                </button>
              </div>
            </div>
            <div>
              <label class="label">Standard-Rolle (ldap_default_role)</label>
              <div class="flex gap-2">
                <select v-model="edits.ldap_default_role" class="input text-sm">
                  <option value="admin">admin</option>
                  <option value="user">user</option>
                  <option value="viewer">viewer</option>
                </select>
                <button class="btn-primary flex-shrink-0 text-sm" :disabled="edits.ldap_default_role === settings.ldap_default_role" @click="save('ldap_default_role')">
                  Speichern
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

  </div>
</template>

<script setup>
import { ref, reactive, watch, onMounted } from 'vue'
import { settingsApi, sshkeysApi, hostsApi } from '../api/index.js'

const settings   = reactive({})
const edits      = reactive({})
const saved      = ref(false)
const hosts      = ref([])
const activeTab  = ref('ssh')
const tabs = [
  { id: 'ssh',     label: 'SSH-Key'   },
  { id: 'ansible', label: 'Ansible'   },
  { id: 'proxy',    label: 'Proxy'     },
  { id: 'alerting', label: 'Alerting'  },
  { id: 'smtp',     label: 'E-Mail'    },
  { id: 'logging', label: 'Logging'   },
  { id: 'ldap',    label: 'LDAP / AD' },
]

const ansibleKeys = ['ansible_inventory', 'ansible_config', 'ansible_ssh_key', 'max_parallel_hosts', 'reboot_after_patch']
const smtpKeys    = ['smtp_host', 'smtp_port', 'smtp_user', 'smtp_password', 'smtp_from', 'smtp_tls']

const ldapTextKeys = ['ldap_url', 'ldap_bind_dn', 'ldap_base_dn', 'ldap_user_filter', 'ldap_admin_group', 'ldap_user_group']
const ldapLabels = {
  ldap_url:         'Server-URL (ldap_url)',
  ldap_bind_dn:     'Service-Account DN (ldap_bind_dn)',
  ldap_base_dn:     'Base DN (ldap_base_dn)',
  ldap_user_filter: 'Benutzer-Filter (ldap_user_filter)',
  ldap_admin_group: 'Admin-Gruppe (ldap_admin_group)',
  ldap_user_group:  'User-Gruppe (ldap_user_group)',
}
const ldapPlaceholders = {
  ldap_url:         'ldap://dc.example.com:389',
  ldap_bind_dn:     'CN=svc-autopatch,OU=ServiceAccounts,DC=example,DC=com',
  ldap_base_dn:     'OU=Users,DC=example,DC=com',
  ldap_user_filter: '(sAMAccountName={username})',
  ldap_admin_group: 'CN=autopatch-admins,OU=Groups,DC=example,DC=com',
  ldap_user_group:  'CN=autopatch-users,OU=Groups,DC=example,DC=com',
}

const key = reactive({
  loading: true, info: {}, file: null, uploading: false,
  generating: false, genType: 'ed25519',
  testing: false, testSelected: [], testOutput: '', msg: '', msgOk: true,
})

const proxy = reactive({ testing: false, result: null })

const deploy = reactive({
  hostId: null, tempUser: '', tempPassword: '', deploying: false, msg: '', msgOk: true,
})

watch(() => deploy.hostId, (id) => {
  const h = hosts.value.find(h => h.id === id)
  if (h) deploy.tempUser = h.ssh_user
})

async function save(k) {
  await settingsApi.update(k, edits[k])
  settings[k] = edits[k]
  saved.value = true
  setTimeout(() => { saved.value = false }, 2000)
}

async function toggleLdap() {
  edits.ldap_enabled = edits.ldap_enabled === 'true' ? 'false' : 'true'
  await save('ldap_enabled')
}

async function toggleCveAlert() {
  edits.cve_alert_enabled = edits.cve_alert_enabled === 'true' ? 'false' : 'true'
  await save('cve_alert_enabled')
}

async function toggleProxy() {
  edits.proxy_enabled = edits.proxy_enabled === 'true' ? 'false' : 'true'
  await save('proxy_enabled')
}

async function testProxy() {
  proxy.testing = true
  proxy.result  = null
  try {
    const { data } = await settingsApi.testProxy()
    proxy.result = data
  } catch (e) {
    proxy.result = { ok: false, error: e.response?.data?.detail ?? 'Fehler' }
  } finally {
    proxy.testing = false
  }
}

function onFileChange(e) { key.file = e.target.files[0] ?? null }

async function uploadKey() {
  key.uploading = true; key.msg = ''
  try {
    const { data } = await sshkeysApi.upload(key.file)
    key.info = { ...key.info, ...data, exists: true }
    key.msg = 'Key erfolgreich hochgeladen'; key.msgOk = true
    await loadKeyInfo()
  } catch (e) {
    key.msg = e.response?.data?.detail ?? 'Fehler beim Upload'; key.msgOk = false
  } finally { key.uploading = false }
}

async function generateKey() {
  if (key.info.exists && !confirm('Bestehenden SSH-Key überschreiben?')) return
  key.generating = true; key.msg = ''
  try {
    await sshkeysApi.generate(key.genType)
    key.msg = `Key (${key.genType}) erfolgreich generiert`; key.msgOk = true
    await loadKeyInfo()
  } catch (e) {
    key.msg = e.response?.data?.detail ?? 'Fehler beim Generieren'; key.msgOk = false
  } finally { key.generating = false }
}

async function deleteKey() {
  if (!confirm('SSH-Key wirklich löschen?')) return
  await sshkeysApi.remove()
  await loadKeyInfo()
  key.msg = 'Key gelöscht'; key.msgOk = true
}

async function testConn() {
  key.testing = true; key.testOutput = ''
  try {
    const { data } = await sshkeysApi.test(key.testSelected)
    key.testOutput = data.output
  } catch (e) {
    key.testOutput = e.response?.data?.detail ?? 'Fehler'
  } finally { key.testing = false }
}

function copyPubKey() {
  navigator.clipboard?.writeText(key.info.public_key)
  key.msg = 'Public Key in die Zwischenablage kopiert'; key.msgOk = true
  setTimeout(() => { key.msg = '' }, 2000)
}

async function deployKey() {
  if (!deploy.hostId || !deploy.tempUser || !deploy.tempPassword) return
  deploy.deploying = true; deploy.msg = ''
  try {
    const { data } = await sshkeysApi.deployKey(deploy.hostId, deploy.tempUser, deploy.tempPassword)
    deploy.msg = `Key erfolgreich auf ${data.hostname} eingespielt`; deploy.msgOk = true
    deploy.tempPassword = ''
  } catch (e) {
    deploy.msg = e.response?.data?.detail ?? 'Fehler beim Einspielen'; deploy.msgOk = false
  } finally { deploy.deploying = false }
}

async function loadKeyInfo() {
  key.loading = true
  try {
    const { data } = await sshkeysApi.info()
    key.info = data
  } finally { key.loading = false }
}

onMounted(async () => {
  const [s, h] = await Promise.all([settingsApi.getAll(), hostsApi.list()])
  Object.assign(settings, s.data)
  Object.assign(edits, s.data)
  hosts.value = h.data
  await loadKeyInfo()
})
</script>

<style scoped>
.fade-enter-active, .fade-leave-active { transition: opacity 0.4s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
