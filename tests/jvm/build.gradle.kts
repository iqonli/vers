// by IQ Online Studio, github.com/iqonli/vers

plugins {
    kotlin("jvm") version "2.1.20"
    application
}

repositories { mavenCentral() }

dependencies {
    implementation("com.google.code.gson:gson:2.11.0")
}

kotlin {
    jvmToolchain(17)
    sourceSets {
        main {
            kotlin.srcDirs("../../lib/kotlin", "src/main/kotlin")
        }
    }
}

sourceSets {
    main {
        java.srcDirs("../../lib/java")
    }
}

application {
    mainClass.set("VersKotlinTestKt")
}
