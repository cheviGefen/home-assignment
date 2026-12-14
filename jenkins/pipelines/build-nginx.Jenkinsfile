// build-nginx: build the Nginx reverse-proxy image, check its config and push it to Docker Hub.

pipeline {
    agent any

    options {
        buildDiscarder(logRotator(numToKeepStr: '10'))
        timeout(time: 15, unit: 'MINUTES')
    }

    environment {
        IMAGE = 'chevihome/nginx-proxy'
    }

    stages {
        stage('Build') {
            steps {
                sh 'docker build --tag "$IMAGE:$BUILD_NUMBER" --tag "$IMAGE:latest" ./nginx'
            }
        }

        stage('Test') {
            steps {
                // Check the image that will be pushed: nginx -T validates the config and
                // prints what was actually loaded; grep proves our proxy rule and the
                // client-address headers are part of it.
                // Nginx refuses to start if the upstream "app" does not resolve, so map it to a dummy address.
                sh '''
                    docker run --rm --add-host app:127.0.0.1 "$IMAGE:$BUILD_NUMBER" nginx -T > nginx-loaded.conf
                    grep "proxy_pass http://app:5000;" nginx-loaded.conf
                    grep "proxy_set_header X-Real-IP *[$]remote_addr;" nginx-loaded.conf
                    grep "proxy_set_header X-Forwarded-For *[$]proxy_add_x_forwarded_for;" nginx-loaded.conf
                '''
            }
        }

        stage('Push') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'dockerhub',
                    usernameVariable: 'DOCKERHUB_USER',
                    passwordVariable: 'DOCKERHUB_TOKEN'
                )]) {
                    sh 'echo "$DOCKERHUB_TOKEN" | docker login --username "$DOCKERHUB_USER" --password-stdin'
                }
                sh 'docker push "$IMAGE:$BUILD_NUMBER"'
                sh 'docker push "$IMAGE:latest"'
            }
        }
    }

    post {
        // Leave nothing behind on the Docker host: no images, no login.
        always {
            sh '''
                docker rmi "$IMAGE:$BUILD_NUMBER" "$IMAGE:latest" > /dev/null 2>&1 || true
                docker logout
            '''
        }
    }
}
