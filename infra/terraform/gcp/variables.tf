variable "project_id" {
  description = "GCP project id (gcloud config get-value project)"
  type        = string
}
variable "region" {
  type    = string
  default = "asia-south1" # Mumbai
}
variable "prefix" {
  type    = string
  default = "medishield"
}
