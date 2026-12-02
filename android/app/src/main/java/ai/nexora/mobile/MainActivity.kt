package ai.nexora.mobile

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.webkit.HttpAuthHandler
import android.webkit.PermissionRequest
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private val preferences by lazy { getSharedPreferences("nexora_mobile", MODE_PRIVATE) }
    private lateinit var root: LinearLayout
    private lateinit var web: WebView
    private lateinit var progress: ProgressBar
    private lateinit var address: EditText
    private lateinit var password: EditText
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private val audioPermission = 42
    private var pendingWebPermission: PermissionRequest? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = android.graphics.Color.rgb(11, 17, 20)
        window.navigationBarColor = android.graphics.Color.rgb(11, 17, 20)
        if (preferences.getString("url", null) == null) {
            showConnectScreen()
        } else {
            showDashboard(preferences.getString("url", "")!!, preferences.getString("password", "")!!)
        }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun showConnectScreen(message: String? = null) {
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(24), dp(24), dp(24), dp(24))
            setBackgroundColor(android.graphics.Color.rgb(11, 17, 20))
        }
        val mascot = TextView(this).apply {
            text = "◉"
            textSize = 48f
            gravity = Gravity.CENTER
            setTextColor(android.graphics.Color.rgb(164, 222, 198))
        }
        val title = TextView(this).apply {
            text = "NEXORA"
            textSize = 26f
            gravity = Gravity.CENTER
            setTextColor(android.graphics.Color.WHITE)
        }
        val description = TextView(this).apply {
            text = message ?: "Connect to NEXORA running on your laptop. Find the HTTPS phone URL in the laptop terminal."
            textSize = 15f
            gravity = Gravity.CENTER
            setTextColor(android.graphics.Color.LTGRAY)
            setPadding(0, dp(12), 0, dp(18))
        }
        address = EditText(this).apply {
            hint = "https://your-laptop.example.ts.net:8443"
            setSingleLine(true)
            setText(preferences.getString("url", ""))
            setTextColor(android.graphics.Color.WHITE)
            setHintTextColor(android.graphics.Color.GRAY)
        }
        password = EditText(this).apply {
            hint = "Phone password shown in laptop terminal"
            setSingleLine(true)
            inputType = 0x81
            setText(preferences.getString("password", ""))
            setTextColor(android.graphics.Color.WHITE)
            setHintTextColor(android.graphics.Color.GRAY)
        }
        val connect = Button(this).apply {
            text = "Connect to NEXORA"
            setOnClickListener {
                val clean = validateUrl(address.text.toString())
                if (clean == null) {
                    showConnectScreen("Enter the HTTPS Tailscale address from the NEXORA laptop terminal, including :8443.")
                    return@setOnClickListener
                }
                val secret = password.text.toString().trim()
                if (secret.isEmpty()) {
                    showConnectScreen("Enter the phone password shown in the laptop terminal.")
                    return@setOnClickListener
                }
                preferences.edit().putString("url", clean).putString("password", secret).apply()
                showDashboard(clean, secret)
            }
        }
        root.addView(mascot, matchWrap())
        root.addView(title, matchWrap())
        root.addView(description, matchWrap())
        root.addView(address, matchWrap())
        root.addView(password, matchWrap())
        root.addView(connect, matchWrap().apply { topMargin = dp(12) })
        setContentView(root)
    }

    private fun validateUrl(raw: String): String? {
        val uri = runCatching { Uri.parse(raw.trim()) }.getOrNull() ?: return null
        val host = uri.host?.lowercase() ?: return null
        if (uri.scheme != "https" || !host.endsWith(".ts.net") || uri.port != 8443) return null
        return uri.buildUpon().path("").query(null).fragment(null).build().toString().trimEnd('/')
    }

    private fun matchWrap() = LinearLayout.LayoutParams(
        LinearLayout.LayoutParams.MATCH_PARENT,
        LinearLayout.LayoutParams.WRAP_CONTENT
    )

    @SuppressLint("SetJavaScriptEnabled")
    private fun showDashboard(url: String, secret: String) {
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(android.graphics.Color.rgb(11, 17, 20))
        }
        val toolbar = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(8), dp(4), dp(8), dp(4))
        }
        val back = Button(this).apply {
            text = "‹"
            contentDescription = "Back"
            setOnClickListener { if (::web.isInitialized && web.canGoBack()) web.goBack() else showConnectScreen() }
        }
        val title = TextView(this).apply {
            text = "NEXORA"
            textSize = 18f
            setTextColor(android.graphics.Color.WHITE)
            setPadding(dp(8), 0, 0, 0)
        }
        val settings = Button(this).apply {
            text = "•••"
            contentDescription = "Connection settings"
            setOnClickListener {
                preferences.edit().remove("url").remove("password").apply()
                web.stopLoading()
                web.destroy()
                showConnectScreen("Enter the phone URL and password from your running NEXORA laptop.")
            }
        }
        toolbar.addView(back)
        toolbar.addView(title, LinearLayout.LayoutParams(0, dp(48), 1f))
        toolbar.addView(settings)
        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
        }
        web = WebView(this)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.mediaPlaybackRequiresUserGesture = true
        web.settings.allowFileAccess = false
        web.settings.allowContentAccess = true
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val next = request?.url ?: return true
                return next.scheme != "https" || next.host != Uri.parse(url).host || next.port != 8443
            }

            override fun onReceivedHttpAuthRequest(view: WebView?, handler: HttpAuthHandler?, host: String?, realm: String?) {
                if (host == Uri.parse(url).host) handler?.proceed("nexora", secret) else handler?.cancel()
            }

            override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: android.webkit.WebResourceError?) {
                if (request?.isForMainFrame == true) {
                    Toast.makeText(this@MainActivity, "NEXORA is offline. Check that it is running on your laptop and Tailscale is connected.", Toast.LENGTH_LONG).show()
                }
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView?, newProgress: Int) {
                progress.progress = newProgress
                progress.visibility = if (newProgress >= 100) View.GONE else View.VISIBLE
            }

            override fun onPermissionRequest(request: PermissionRequest) {
                val wantsAudio = request.resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)
                if (!wantsAudio) {
                    request.deny()
                    return
                }
                if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                } else {
                    pendingWebPermission = request
                    requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), audioPermission)
                }
            }

            override fun onShowFileChooser(
                view: WebView?,
                callback: ValueCallback<Array<Uri>>?,
                params: FileChooserParams?
            ): Boolean {
                fileCallback?.onReceiveValue(null)
                fileCallback = callback
                val pick = Intent(Intent.ACTION_GET_CONTENT).apply {
                    type = "*/*"
                    addCategory(Intent.CATEGORY_OPENABLE)
                    putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain", "text/markdown", "text/csv"))
                }
                startActivityForResult(Intent.createChooser(pick, "Choose a document for NEXORA"), 43)
                return true
            }
        }
        root.addView(toolbar)
        root.addView(progress)
        root.addView(web, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(root)
        web.loadUrl(url)
    }

    @Deprecated("Use Activity Result API in a future cleanup")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 43) {
            val selected = if (resultCode == RESULT_OK) data?.data else null
            fileCallback?.onReceiveValue(if (selected == null) null else arrayOf(selected))
            fileCallback = null
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == audioPermission) {
            val request = pendingWebPermission
            pendingWebPermission = null
            if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
                request?.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
            } else {
                request?.deny()
            }
        }
    }

    override fun onBackPressed() {
        if (::web.isInitialized && web.canGoBack()) web.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        if (::web.isInitialized) web.destroy()
        super.onDestroy()
    }
}
