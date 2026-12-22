# Day 3 bonus: the same Helm chart on a second cloud.
resource "google_project_service" "apis" {
  for_each           = toset(["container.googleapis.com", "artifactregistry.googleapis.com", "generativelanguage.googleapis.com"])
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "repo" {
  repository_id = var.prefix
  location      = var.region
  format        = "DOCKER"
  description   = "MediShield images"
  depends_on    = [google_project_service.apis]
}

# Autopilot: Google runs the nodes, you pay per pod. Good for a short demo.
resource "google_container_cluster" "gke" {
  name                = "${var.prefix}-gke"
  location            = var.region
  enable_autopilot    = true
  deletion_protection = false
  depends_on          = [google_project_service.apis]
}
