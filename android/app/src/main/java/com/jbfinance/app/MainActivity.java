package com.jbfinance.app;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Message;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ProgressBar;

public class MainActivity extends Activity {
    static final String HOME = "https://jb-finance.streamlit.app/";
    WebView web;
    ProgressBar bar;

    static boolean inside(Uri u) {
        String h = u.getHost();
        if (h == null) return true;
        return h.endsWith("streamlit.app") || h.endsWith("streamlit.io") || h.endsWith("streamlitapp.com")
            || h.endsWith("github.com") || h.endsWith("githubusercontent.com");
    }

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        Window w = getWindow();
        boolean night = (getResources().getConfiguration().uiMode
            & android.content.res.Configuration.UI_MODE_NIGHT_MASK) == android.content.res.Configuration.UI_MODE_NIGHT_YES;
        int bg = night ? Color.rgb(14, 17, 23) : Color.WHITE;
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(bg);
        web = new WebView(this);
        web.setBackgroundColor(bg);
        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        root.addView(bar, new FrameLayout.LayoutParams(-1, 12));
        setContentView(root);
        // 안드로이드 15부터 화면이 상태바 밑까지 넓어져요 → 상태바·내비바·키보드만큼 안쪽으로 띄워요
        root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override public WindowInsets onApplyWindowInsets(View v, WindowInsets in) {
                if (Build.VERSION.SDK_INT >= 30) {
                    android.graphics.Insets i = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
                    v.setPadding(i.left, i.top, i.right, i.bottom);
                } else {
                    v.setPadding(in.getSystemWindowInsetLeft(), in.getSystemWindowInsetTop(),
                        in.getSystemWindowInsetRight(), in.getSystemWindowInsetBottom());
                }
                return in;
            }
        });
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = w.getInsetsController();
            if (c != null) {
                int light = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                c.setSystemBarsAppearance(night ? 0 : light, light);
            }
        } else if (!night) {
            w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR);
        }
        if (Build.VERSION.SDK_INT < 35) { w.setStatusBarColor(bg); w.setNavigationBarColor(bg); }
        // 뒤로가기: 안드로이드 13 이상은 새 방식으로 받아요
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT,
                new android.window.OnBackInvokedCallback() {
                    @Override public void onBackInvoked() { if (web.canGoBack()) web.goBack(); else finish(); }
                });
        }

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setSupportMultipleWindows(true);
        s.setJavaScriptCanOpenWindowsAutomatically(true);
        if (Build.VERSION.SDK_INT >= 21) {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
            android.webkit.CookieManager.getInstance().setAcceptThirdPartyCookies(web, true);
        }
        web.setWebChromeClient(new WebChromeClient() {
            @Override public void onProgressChanged(WebView v, int p) {
                bar.setProgress(p);
                bar.setVisibility(p >= 100 ? View.GONE : View.VISIBLE);
            }
            // 새 창으로 여는 링크(뉴스·공시)는 휴대폰 인터넷 앱으로 열어요
            @Override public boolean onCreateWindow(WebView v, boolean dialog, boolean user, Message msg) {
                WebView.HitTestResult h = v.getHitTestResult();
                String direct = h != null ? h.getExtra() : null;
                if (direct != null && (direct.startsWith("http://") || direct.startsWith("https://"))) {
                    openExternal(Uri.parse(direct));
                    return false;
                }
                final WebView tmp = new WebView(MainActivity.this);
                tmp.setWebViewClient(new WebViewClient() {
                    boolean done = false;
                    void go(String url) {
                        if (done || url == null || url.equals("about:blank")) return;
                        done = true;
                        openExternal(Uri.parse(url));
                        tmp.post(new Runnable() { public void run() { tmp.destroy(); } });
                    }
                    @SuppressWarnings("deprecation")
                    @Override public boolean shouldOverrideUrlLoading(WebView w, String url) { go(url); return true; }
                    @Override public void onPageStarted(WebView w, String url, android.graphics.Bitmap f) { go(url); w.stopLoading(); }
                });
                ((WebView.WebViewTransport) msg.obj).setWebView(tmp);
                msg.sendToTarget();
                return true;
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @SuppressWarnings("deprecation")
            @Override public boolean shouldOverrideUrlLoading(WebView v, String url) {
                return openOutside(Uri.parse(url));
            }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) showOffline();
            }
            @SuppressWarnings("deprecation")
            @Override public void onReceivedError(WebView v, int code, String d, String url) {
                if (url != null && url.equals(v.getUrl())) showOffline();
            }
        });
        if (b != null) web.restoreState(b); else web.loadUrl(HOME);
    }

    boolean openOutside(Uri u) {
        String sch = u.getScheme();
        if (("http".equals(sch) || "https".equals(sch)) && inside(u)) return false;
        openExternal(u);
        return true;
    }

    void openExternal(Uri u) {
        try {
            Intent i = new Intent(Intent.ACTION_VIEW, u);
            i.addCategory(Intent.CATEGORY_BROWSABLE);
            startActivity(i);
        } catch (Exception ignored) { }
    }

    void showOffline() {
        String html = "<html><head><meta name='viewport' content='width=device-width,initial-scale=1'></head>"
            + "<body style='font-family:sans-serif;text-align:center;padding:60px 24px;color:#222'>"
            + "<div style='font-size:48px'>📶</div><h3>인터넷 연결을 확인해 주세요</h3>"
            + "<p style='color:#666'>와이파이나 모바일 데이터가 켜져 있는지 확인한 뒤 다시 시도해요.</p>"
            + "<a href='" + HOME + "' style='display:inline-block;margin-top:16px;padding:12px 28px;background:#e0464e;"
            + "color:#fff;border-radius:10px;text-decoration:none'>다시 시도</a></body></html>";
        web.loadDataWithBaseURL(HOME, html, "text/html", "utf-8", null);
    }

    @Override protected void onSaveInstanceState(Bundle o) { super.onSaveInstanceState(o); web.saveState(o); }

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        if (web.canGoBack()) web.goBack(); else super.onBackPressed();
    }
}
