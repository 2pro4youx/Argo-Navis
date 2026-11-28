# Keep receivers, services, and activities intact
-keep class com.argo.alert.MainActivity { *; }
-keep class com.argo.alert.AlertService { *; }
-keep class com.argo.alert.BootReceiver { *; }
-keep class com.argo.alert.AdminReceiver { *; }
-keep class com.argo.alert.AlertActivity { *; }

# Keep osmdroid classes used via reflection / XML attributes
-keep class org.osmdroid.** { *; }
-dontwarn org.osmdroid.**
-dontwarn org.slf4j.**
