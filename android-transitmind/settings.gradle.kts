pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }
rootProject.name = "TransitMind"
include(":app", ":core", ":feature-map", ":feature-stop", ":feature-journey", ":feature-alerts", ":feature-settings")
