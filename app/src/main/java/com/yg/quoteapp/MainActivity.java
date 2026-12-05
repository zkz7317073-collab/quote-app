package com.yg.quoteapp;

import android.annotation.SuppressLint;
import android.os.Bundle;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.appcompat.app.AppCompatActivity;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

public class MainActivity extends AppCompatActivity {

    private WebView web;
    private int port = 0;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (!Python.isStarted()) Python.start(new AndroidPlatform(this));

        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, android.webkit.WebResourceError err) {
                // 本地服务掉了：重启后重新加载
                startPy();
                view.postDelayed(() -> view.loadUrl("http://127.0.0.1:" + port + "/"), 400);
            }
        });
        setContentView(web);

        startPy();
        web.loadUrl("http://127.0.0.1:" + port + "/");
    }

    private void startPy() {
        try {
            Python py = Python.getInstance();
            PyObject mod = py.getModule("quote");
            PyObject r = mod.callAttr("start_server", getFilesDir().getAbsolutePath(), port);
            port = r.toJava(int.class);
        } catch (Exception e) {
            if (port == 0) port = 8900;
        }
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}
